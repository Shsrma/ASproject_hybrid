"""IPFS client for distributed file storage."""

import json
import logging
import tempfile
from pathlib import Path
from typing import Optional

import requests

from blocksharecloud.exceptions import (
    IPFSError,
    IPFSNotFoundError,
    IPFSPinError,
    ValidationError,
)
from blocksharecloud.services.validators import IPFSValidator

logger = logging.getLogger(__name__)

# Phrases Kubo's HTTP API uses in error bodies for content that cannot be
# located, across the add/cat/pin endpoints. Matched case-insensitively
# against the (small, truncated) error message only - never against
# arbitrary response bytes.
_NOT_FOUND_MARKERS = ("not found", "no such", "merkledag: not found")

# Hard ceiling on how much of an error body we will ever pull off the wire,
# decode, or log, so a hostile/misbehaving node returning a huge error body
# can't be used to exhaust memory, flood logs, or stall the request thread.
# This is enforced by reading the response in small chunks and stopping
# (then closing the connection) the moment this many bytes have been
# collected - see _read_error_snippet - not by slicing an already-fully
# loaded response.content, which would defeat the bound entirely.
_MAX_ERROR_BODY_BYTES = 2048

# Chunk size used while bounding an error-body read.
_ERROR_BODY_CHUNK_SIZE = 512


class IPFSClient:
    """Client for interacting with an IPFS HTTP API (Kubo daemon, gateway, or pinning provider).

    This client speaks Kubo's RPC API directly (``/api/v0/add``,
    ``/api/v0/cat``, ``/api/v0/pin/ls``, ``/api/v0/object/stat``). A
    third-party endpoint is only compatible if it implements these same
    operations with the same request/response shapes - generic HTTP bearer
    or basic auth support (which this client has) says nothing about
    whether a given provider's API actually behaves like Kubo's. See
    docs/milestones/MILESTONE_3_IPFS_IMPLEMENTATION_AND_VERIFICATION_REPORT.md for the
    exact operation-by-operation compatibility requirements; no specific
    third-party provider's compatibility has been verified by this project.
    """

    def __init__(
        self,
        host: str = "http://127.0.0.1:5001",
        timeout: int = 30,
        auth_token: Optional[str] = None,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        max_download_bytes: Optional[int] = None,
        verify_pin: bool = False,
    ):
        """
        Initialize IPFS client.

        Args:
            host: IPFS API endpoint URL (local daemon, remote Kubo node, or
                a provider endpoint that implements the same Kubo RPC
                operations - see class docstring).
            timeout: Request timeout in seconds, applied to both connect
                and read phases of every request.
            auth_token: Optional bearer token, for providers that require
                ``Authorization: Bearer <token>`` (e.g. some pinning services).
            api_key: Optional HTTP basic-auth username/key.
            api_secret: Optional HTTP basic-auth password/secret. Used with
                api_key; ignored if api_key is not set.
            max_download_bytes: Optional cap on bytes read from a single
                download response, to bound memory/disk use against an
                oversized or malicious response. None disables the cap.
            verify_pin: If True, confirm with the node that an uploaded CID
                is actually pinned (via ``pin/ls``) and raise IPFSPinError
                if it is not, rather than trusting the add response alone.
                Requires the configured endpoint to support
                ``/api/v0/pin/ls``.
        """
        self.host = host
        self.timeout = timeout
        self.auth_token = auth_token
        self.api_key = api_key
        self.api_secret = api_secret
        self.max_download_bytes = max_download_bytes
        self.verify_pin = verify_pin

    def _auth_kwargs(self) -> dict:
        """Build requests auth/header kwargs without ever logging credentials."""
        kwargs: dict = {}
        headers = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        if headers:
            kwargs["headers"] = headers
        if self.api_key:
            kwargs["auth"] = (self.api_key, self.api_secret or "")
        return kwargs

    @staticmethod
    def _read_error_snippet(response: "requests.Response") -> str:
        """Genuinely bounded, best-effort extraction of an error message.

        Reads at most _MAX_ERROR_BODY_BYTES raw bytes directly off the
        response stream - never touches response.content/response.text,
        which would force the full body to be pulled over the wire first
        and only bound it afterward. The connection is always closed
        afterward, whether or not the full body was read, so a large
        remaining body is never left to be pulled in later. Never includes
        request headers (so credentials/auth tokens can't leak into logs
        or error messages), only bytes from the response body itself.
        """
        raw = bytearray()
        try:
            for chunk in response.iter_content(chunk_size=_ERROR_BODY_CHUNK_SIZE):
                if not chunk:
                    continue
                raw.extend(chunk)
                if len(raw) >= _MAX_ERROR_BODY_BYTES:
                    break
        except Exception:
            pass
        finally:
            try:
                response.close()
            except Exception:
                pass

        body = bytes(raw[:_MAX_ERROR_BODY_BYTES])
        try:
            parsed = json.loads(body.decode("utf-8", errors="replace"))
            if isinstance(parsed, dict) and "Message" in parsed:
                return str(parsed["Message"])[:_MAX_ERROR_BODY_BYTES]
        except (ValueError, UnicodeDecodeError):
            pass
        return body.decode("utf-8", errors="replace")

    def upload_file(self, file_path: str | Path) -> str:
        """
        Upload file to IPFS and pin it.

        Args:
            file_path: Path to file to upload

        Returns:
            IPFS hash (CID) of uploaded file

        Raises:
            IPFSError: If upload fails, the response is malformed, the
                returned CID is not a syntactically valid CID, or (when
                verify_pin is enabled) the content cannot be confirmed pinned.
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise IPFSError(f"File not found: {file_path}")

        try:
            url = f"{self.host}/api/v0/add"
            with open(file_path, "rb") as f:
                response = requests.post(
                    url,
                    files={"file": f},
                    # pin=true is explicit rather than relying on each
                    # node/provider's implicit default for the add endpoint.
                    params={"pin": "true"},
                    timeout=self.timeout,
                    stream=True,
                    **self._auth_kwargs(),
                )
            with response:
                if not response.ok:
                    snippet = self._read_error_snippet(response)
                    raise IPFSError(
                        f"IPFS add returned HTTP {response.status_code}: {snippet}"
                    )

                try:
                    payload = response.json()
                except ValueError as e:
                    raise IPFSError("IPFS add returned a non-JSON response") from e

            if not isinstance(payload, dict):
                raise IPFSError("IPFS add returned an unexpected response shape")

            ipfs_hash = payload.get("Hash")
            if not ipfs_hash or not isinstance(ipfs_hash, str):
                raise IPFSError("No hash in IPFS response")

            try:
                IPFSValidator.validate_hash(ipfs_hash)
            except ValidationError as e:
                raise IPFSError(
                    f"IPFS add returned a malformed/invalid CID: {e}"
                ) from e

        except requests.RequestException as e:
            logger.error(f"IPFS upload failed: {e}")
            raise IPFSError(f"IPFS upload failed: {e}") from e

        if self.verify_pin:
            self._confirm_pinned(ipfs_hash)

        logger.info(f"Uploaded {file_path.name} to IPFS: {ipfs_hash}")
        return ipfs_hash

    def _confirm_pinned(self, ipfs_hash: str) -> None:
        """Confirm a CID is pinned; raise IPFSPinError if it is not.

        Requires the configured endpoint to support ``/api/v0/pin/ls``;
        not every third-party pinning-provider API necessarily does.
        """
        try:
            url = f"{self.host}/api/v0/pin/ls"
            # Kubo's RPC API rejects GET on every /api/v0/* endpoint with
            # 405 Method Not Allowed - confirmed against a real v0.27.0
            # daemon during infrastructure validation. All requests here
            # use POST to match (add/cat already did; this one and
            # get_file_size below did not, which would have made every
            # real upload fail under the default IPFS_VERIFY_PIN=true).
            response = requests.post(
                url,
                params={"arg": ipfs_hash, "type": "recursive"},
                timeout=self.timeout,
                stream=True,
                **self._auth_kwargs(),
            )
            with response:
                if not response.ok:
                    snippet = self._read_error_snippet(response)
                    raise IPFSPinError(
                        f"Pin verification failed for {ipfs_hash}: {snippet}"
                    )
                try:
                    payload = response.json()
                except ValueError as e:
                    raise IPFSPinError(
                        f"Pin verification returned a non-JSON response for {ipfs_hash}"
                    ) from e

            pinned_keys = payload.get("Keys") if isinstance(payload, dict) else None
            if not isinstance(pinned_keys, dict) or ipfs_hash not in pinned_keys:
                raise IPFSPinError(f"Content {ipfs_hash} is not pinned")

        except requests.RequestException as e:
            logger.error(f"IPFS pin verification failed: {e}")
            raise IPFSPinError(f"Pin verification failed: {e}") from e

    def download_file(
        self,
        ipfs_hash: str,
        download_folder: str | Path
    ) -> Path:
        """
        Download file from IPFS.

        Args:
            ipfs_hash: IPFS hash (CID) of file
            download_folder: Directory to save file to

        Returns:
            Path to downloaded file

        Raises:
            IPFSNotFoundError: If the content does not exist or is unreachable.
            IPFSError: If the download otherwise fails, is incomplete, or
                exceeds the configured size limit.
        """
        download_folder = Path(download_folder)
        download_folder.mkdir(exist_ok=True, parents=True)

        tmp_path: Optional[Path] = None
        try:
            url = f"{self.host}/api/v0/cat?arg={ipfs_hash}"
            response = requests.post(
                url,
                stream=True,
                timeout=self.timeout,
                **self._auth_kwargs(),
            )
            with response:
                if not response.ok:
                    snippet = self._read_error_snippet(response)
                    if response.status_code == 404 or any(
                        marker in snippet.lower() for marker in _NOT_FOUND_MARKERS
                    ):
                        raise IPFSNotFoundError(f"Content not found for {ipfs_hash}")
                    raise IPFSError(
                        f"IPFS cat returned HTTP {response.status_code}: {snippet}"
                    )

                # Stream into a temp file first so a mid-transfer failure
                # never leaves a partial/corrupted file at the final path.
                with tempfile.NamedTemporaryFile(
                    dir=download_folder, prefix=".ipfs_dl_", delete=False
                ) as tmp_f:
                    tmp_path = Path(tmp_f.name)
                    written = 0
                    for chunk in response.iter_content(8192):
                        if not chunk:
                            continue
                        written += len(chunk)
                        if self.max_download_bytes and written > self.max_download_bytes:
                            raise IPFSError(
                                f"Download of {ipfs_hash} exceeded maximum allowed size "
                                f"of {self.max_download_bytes} bytes"
                            )
                        tmp_f.write(chunk)

            final_path = download_folder / ipfs_hash
            tmp_path.replace(final_path)
            tmp_path = None

            logger.info(f"Downloaded {ipfs_hash} from IPFS")
            return final_path

        except requests.RequestException as e:
            logger.error(f"IPFS download failed: {e}")
            raise IPFSError(f"IPFS download failed: {e}") from e
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def get_file_size(self, ipfs_hash: str) -> int:
        """
        Get size of file in IPFS.

        Args:
            ipfs_hash: IPFS hash (CID)

        Returns:
            File size in bytes

        Raises:
            IPFSError: If operation fails
        """
        try:
            url = f"{self.host}/api/v0/object/stat?arg={ipfs_hash}"
            # See _confirm_pinned: Kubo's RPC API rejects GET with 405 on
            # every /api/v0/* endpoint, confirmed against a real daemon.
            response = requests.post(
                url,
                timeout=self.timeout,
                stream=True,
                **self._auth_kwargs(),
            )
            with response:
                if not response.ok:
                    snippet = self._read_error_snippet(response)
                    raise IPFSError(
                        f"IPFS object/stat returned HTTP {response.status_code}: {snippet}"
                    )

                try:
                    payload = response.json()
                except ValueError as e:
                    raise IPFSError("IPFS object/stat returned a non-JSON response") from e

            size = payload.get("CumulativeSize", 0) if isinstance(payload, dict) else 0
            return size

        except requests.RequestException as e:
            logger.error(f"Failed to get IPFS file size: {e}")
            raise IPFSError(f"Failed to get file size: {e}") from e
