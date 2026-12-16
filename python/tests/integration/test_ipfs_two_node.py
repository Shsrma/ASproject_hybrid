"""Real-infrastructure two-node IPFS integration tests.

This is the ONLY test module in the suite that talks to real IPFS
daemons. Nothing in it is mocked. It is split into two independently
gated scenarios, because they have different infrastructure
requirements and must not block each other:

  Scenario A - cross-node retrieval (class TestTwoNodeRetrieval):
      Requires TWO independently reachable IPFS HTTP APIs
      (IPFS_NODE_A_HOST, IPFS_NODE_B_HOST). Uploads through Node A,
      establishes swarm connectivity between the two nodes explicitly
      (does not rely on public DHT discovery completing in time),
      retrieves the same CID through Node B, and checks SHA-256 equality.

  Scenario B - unavailable-node handling (class TestUnavailableNodeHandling):
      Requires NOTHING beyond the IPFSClient code itself. It does not
      depend on IPFS_NODE_A_HOST/IPFS_NODE_B_HOST being set at all, and
      runs independently of Scenario A. It proves that a real connection
      failure (not a mock) against a genuinely unreachable endpoint is
      converted into a controlled IPFSError, not a hang or an unhandled
      exception.

      IMPORTANT: the "deliberately unreachable endpoint" variant
      (connecting to a closed local port) proves the client's failure
      handling against a real refused TCP connection. It does NOT prove
      anything about a specific node being "stopped" - no claim to that
      effect is made or should be inferred from it. A second, optional
      variant genuinely stops and restarts a real Docker container
      (gated on IPFS_NODE_A_CONTAINER + a reachable Docker daemon) for
      anyone who wants that stronger guarantee; it is skipped
      independently of both the unreachable-endpoint test and Scenario A.

Both nodes for Scenario A must be genuinely independent daemons - two
separate processes/containers with their own repositories - not two
API endpoints pointed at the same underlying IPFS_PATH or a shared bind
mount. The retrieval proves network-level cross-node propagation only
if the nodes do not already share a backing store.

How to actually execute Scenario A (reproducible instructions):

    1. Start two independent Kubo daemons, each with its own repo,
       e.g. via Docker (distinct containers, distinct named volumes -
       no shared bind mount between them):

         docker run -d --name ipfs-a -p 5001:5001 -p 4001:4001 ^
             -v ipfs-a-data:/data/ipfs ipfs/kubo:v0.27.0
         docker run -d --name ipfs-b -p 5002:5001 -p 4002:4001 ^
             -v ipfs-b-data:/data/ipfs ipfs/kubo:v0.27.0

       (Windows cmd line-continuation shown as a caret; use a single
       line, or an appropriate continuation character, in PowerShell
       or bash.)

    2. Export the two nodes' API endpoints before running pytest:

         set IPFS_NODE_A_HOST=http://127.0.0.1:5001
         set IPFS_NODE_B_HOST=http://127.0.0.1:5002

       Optionally override the propagation timeout (seconds, default 60):

         set IPFS_TWO_NODE_TIMEOUT=90

       If both nodes run with IPFS_PROFILE=server on the same Docker
       bridge network (as above), their self-reported addresses will NOT
       include a dialable address for each other - this was discovered
       during real validation and is explained in _connect_peers'
       docstring. Supply a directly-dialable override instead:

         docker inspect -f "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}" ipfs-a
             -> gives <node-a-ip>
         curl -s -X POST http://127.0.0.1:5001/api/v0/id
             -> gives the "ID" field, <node-a-peer-id>
         set IPFS_NODE_A_SWARM_ADDR=/ip4/<node-a-ip>/tcp/4001/p2p/<node-a-peer-id>

    3. Run just Scenario A:

         cd python
         set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
         python -m pytest tests/integration/test_ipfs_two_node.py::TestTwoNodeRetrieval ^
             -o addopts="" -v

How to execute Scenario B's optional real-stop variant (requires Docker):

         set IPFS_NODE_A_HOST=http://127.0.0.1:5001
         set IPFS_NODE_A_CONTAINER=ipfs-a
         cd python
         set PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
         python -m pytest tests/integration/test_ipfs_two_node.py::TestUnavailableNodeHandling ^
             -o addopts="" -v

Without the relevant env vars set and reachable, each scenario's tests
are SKIPPED with an explicit, scenario-specific reason - never silently
passed and never reported as a real pass. Scenario B's basic
unreachable-endpoint test has NO such gate and always actually runs.

STATUS IN THIS REPOSITORY'S LAST VERIFICATION RUN: Scenario A was NOT
EXECUTED (no Docker daemon, no IPFS daemon reachable). Scenario B's
unreachable-endpoint test WAS executed (it requires no infrastructure).
Scenario B's real-stop variant was NOT EXECUTED (no Docker/container
available). See MILESTONE_3_IPFS_IMPLEMENTATION_AND_VERIFICATION_REPORT.md
for the exact command output recorded at that time.
"""

import hashlib
import os
import shutil
import subprocess
import time

import pytest
import requests

from blocksharecloud.core.ipfs_client import IPFSClient
from blocksharecloud.exceptions import IPFSError

NODE_A_HOST = os.getenv("IPFS_NODE_A_HOST")
NODE_B_HOST = os.getenv("IPFS_NODE_B_HOST")
NODE_A_CONTAINER = os.getenv("IPFS_NODE_A_CONTAINER")
PROPAGATION_TIMEOUT_SECONDS = float(os.getenv("IPFS_TWO_NODE_TIMEOUT", "60"))
# Explicit dial-target override, for setups where a node's self-reported
# addresses can't be used to reach it - see _connect_peers for why this
# exists; it was added after real validation surfaced the exact problem.
NODE_A_SWARM_ADDR = os.getenv("IPFS_NODE_A_SWARM_ADDR")
NODE_B_SWARM_ADDR = os.getenv("IPFS_NODE_B_SWARM_ADDR")


def _node_reachable(host: str) -> bool:
    if not host:
        return False
    try:
        resp = requests.post(f"{host}/api/v0/version", timeout=3)
        return resp.ok
    except requests.RequestException:
        return False


def _node_id(host: str) -> str:
    """Return a node's peer ID via /api/v0/id."""
    resp = requests.post(f"{host}/api/v0/id", timeout=5)
    resp.raise_for_status()
    return resp.json()["ID"]


def _node_addresses(host: str) -> list:
    """Return a node's advertised swarm multiaddrs via /api/v0/id."""
    resp = requests.post(f"{host}/api/v0/id", timeout=5)
    resp.raise_for_status()
    return resp.json().get("Addresses", [])


def _connect_peers(from_host: str, to_host: str, to_swarm_addr_override: str = None) -> None:
    """Explicitly connect two nodes' swarms rather than relying on DHT discovery.

    Public-DHT discovery between two freshly started daemons is not
    guaranteed to complete within any particular short window, so this
    test establishes connectivity explicitly via /api/v0/swarm/connect.

    Real validation against two Kubo containers on the same Docker bridge
    network (run as part of this project's infrastructure validation)
    surfaced a genuine problem with the obvious approach of dialing the
    target's self-reported addresses from /api/v0/id: Kubo's "server"
    connection-manager profile (set via IPFS_PROFILE=server, which this
    repo's docker-compose.yml already uses for its ipfs service) filters
    private/LAN address ranges - including the 172.x Docker bridge subnet
    both containers actually share - out of both /api/v0/id's "Addresses"
    field and /api/v0/swarm/addrs/local. Two such nodes on the same
    Docker bridge therefore cannot discover a dialable address for each
    other from their own self-reports; only their public/relay addresses
    (if any) show up, which are often not reachable between two local
    containers. Confirmed during real validation: swarm/connect against
    the correct Docker-bridge IP for the peer (obtained via
    `docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' <container>`,
    combined with the peer ID from /api/v0/id) succeeds and the peer then
    appears in /api/v0/swarm/peers - the daemons themselves have no
    trouble connecting once given a dialable address; only the
    self-reported address list was misleading for this topology.

    So: if to_swarm_addr_override is given (e.g. from
    IPFS_NODE_B_SWARM_ADDR), dial that address directly - the caller is
    expected to have resolved it correctly (a full multiaddr including
    the target's peer ID, such as "/ip4/172.17.0.3/tcp/4001/p2p/<id>").
    Otherwise fall back to the target's self-reported addresses, which is
    the correct approach for two genuinely separate-host/public nodes
    where this address-filtering problem does not apply.
    """
    if to_swarm_addr_override:
        target_addrs = [to_swarm_addr_override]
    else:
        target_addrs = _node_addresses(to_host)
        if not target_addrs:
            raise RuntimeError(f"Node at {to_host} advertised no swarm addresses")

    last_error = None
    for addr in target_addrs:
        try:
            resp = requests.post(
                f"{from_host}/api/v0/swarm/connect",
                params={"arg": addr},
                timeout=10,
            )
            if resp.ok:
                return
            last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
        except requests.RequestException as e:
            last_error = str(e)
    raise RuntimeError(
        f"Could not connect {from_host} to any address of {to_host} "
        f"(tried {target_addrs}): {last_error}"
    )


_two_nodes_configured = bool(NODE_A_HOST and NODE_B_HOST)
_two_nodes_reachable = (
    _two_nodes_configured
    and _node_reachable(NODE_A_HOST)
    and _node_reachable(NODE_B_HOST)
)

_docker_available = shutil.which("docker") is not None


class TestTwoNodeRetrieval:
    """Scenario A: upload via Node A, retrieve the same content via Node B.

    Gated on IPFS_NODE_A_HOST and IPFS_NODE_B_HOST both being set and
    reachable. Independent of Scenario B below - does not block, and is
    not blocked by, the unavailable-node tests.
    """

    pytestmark = pytest.mark.skipif(
        not _two_nodes_reachable,
        reason=(
            "Scenario A requires IPFS_NODE_A_HOST and IPFS_NODE_B_HOST env vars "
            "pointing at two reachable, independent IPFS HTTP APIs. NOT EXECUTED "
            "in this environment - see module docstring for setup instructions."
        ),
    )

    def test_node_b_retrieves_content_pinned_on_node_a(self, tmp_path):
        content = f"two-node integration payload {time.time()}".encode()
        expected_sha256 = hashlib.sha256(content).hexdigest()

        src_file = tmp_path / "two_node_payload.txt"
        src_file.write_bytes(content)

        node_a = IPFSClient(NODE_A_HOST, timeout=30, verify_pin=True)
        node_b = IPFSClient(NODE_B_HOST, timeout=30)

        # 1. Node A receives and pins the file (verify_pin=True makes
        #    upload_file itself confirm pinning via pin/ls and raise if
        #    the node does not report it pinned).
        cid = node_a.upload_file(src_file)
        assert cid

        # Establish peer connectivity explicitly rather than assuming
        # public DHT discovery will complete within this test's window.
        # See _connect_peers' docstring: IPFS_NODE_A_SWARM_ADDR lets the
        # caller supply a directly-dialable address when the target's
        # self-reported addresses are filtered (e.g. IPFS_PROFILE=server
        # on two same-Docker-bridge nodes).
        _connect_peers(NODE_B_HOST, NODE_A_HOST, to_swarm_addr_override=NODE_A_SWARM_ADDR)

        # 2 & 3. Node B retrieves the same CID; verify SHA-256 equality.
        # Retries across a configurable timeout: swarm connect succeeding
        # does not guarantee the block transfer itself is instantaneous.
        download_dir = tmp_path / "downloaded"
        deadline = time.monotonic() + PROPAGATION_TIMEOUT_SECONDS
        last_error = None
        result_path = None
        while time.monotonic() < deadline:
            try:
                result_path = node_b.download_file(cid, download_dir)
                break
            except IPFSError as e:
                last_error = e
                time.sleep(2)

        if result_path is None:
            pytest.fail(
                f"Node B never retrieved {cid} from Node A within "
                f"{PROPAGATION_TIMEOUT_SECONDS}s: {last_error}"
            )

        retrieved = result_path.read_bytes()
        assert hashlib.sha256(retrieved).hexdigest() == expected_sha256


class TestUnavailableNodeHandling:
    """Scenario B: a real (non-mocked) connection failure must be handled cleanly.

    The first test below requires NO environment configuration and
    always runs - it is independent of Scenario A and of whether
    IPFS_NODE_A_HOST/IPFS_NODE_B_HOST are set. It proves the client's
    behavior against a genuinely refused TCP connection, not a mock.

    It does NOT prove that a specific, previously running node was
    stopped mid-session - that stronger scenario is the optional
    real-stop variant below, gated separately on Docker + a named
    container.
    """

    def test_connection_to_unreachable_endpoint_raises_controlled_ipfs_error(
        self, tmp_path
    ):
        """A real refused connection must raise IPFSError, not hang or crash.

        This uses a deliberately unreachable localhost port - it proves
        the client's own failure-handling path against a real TCP
        connection refusal, not a mock. It makes no claim about any
        particular node having been running and then stopped.
        """
        unreachable_client = IPFSClient("http://127.0.0.1:1", timeout=3)
        src_file = tmp_path / "unreachable_payload.txt"
        src_file.write_bytes(b"irrelevant content")

        with pytest.raises(IPFSError):
            unreachable_client.upload_file(src_file)

    @pytest.mark.skipif(
        not (NODE_A_HOST and NODE_A_CONTAINER and _docker_available),
        reason=(
            "Real-stop variant requires IPFS_NODE_A_HOST, IPFS_NODE_A_CONTAINER "
            "(the name of a running Docker container for that node), and a "
            "reachable `docker` CLI. NOT EXECUTED in this environment."
        ),
    )
    def test_node_a_genuinely_stopped_is_reported_cleanly(self, tmp_path):
        """Stop a real, previously-running Node A container and confirm the
        client reports the resulting failure as IPFSError, then restart it.

        This is the stronger guarantee the basic unreachable-endpoint test
        above does not provide: it proves behavior against an actual node
        that was running and was then stopped, not merely an endpoint that
        was never listening.
        """
        assert _node_reachable(NODE_A_HOST), (
            f"Precondition failed: {NODE_A_HOST} must be reachable before "
            "this test stops it."
        )

        client = IPFSClient(NODE_A_HOST, timeout=5)
        src_file = tmp_path / "stop_test_payload.txt"
        src_file.write_bytes(b"content written before the node is stopped")

        subprocess.run(
            ["docker", "stop", NODE_A_CONTAINER],
            check=True,
            capture_output=True,
            timeout=30,
        )
        try:
            # Give the container a moment to actually release the port.
            for _ in range(10):
                if not _node_reachable(NODE_A_HOST):
                    break
                time.sleep(1)

            with pytest.raises(IPFSError):
                client.upload_file(src_file)
        finally:
            subprocess.run(
                ["docker", "start", NODE_A_CONTAINER],
                check=True,
                capture_output=True,
                timeout=30,
            )
            for _ in range(15):
                if _node_reachable(NODE_A_HOST):
                    break
                time.sleep(1)
