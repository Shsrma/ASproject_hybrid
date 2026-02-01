"""Communication bridge with Java microservice."""

import logging
from typing import Any, Dict, Optional

import requests

from blocksharecloud.exceptions import JavaBridgeError

logger = logging.getLogger(__name__)


class JavaBridge:
    """Client for communicating with Java microservice."""

    def __init__(self, base_url: str, timeout: int = 5):
        """
        Initialize Java bridge.

        Args:
            base_url: Base URL of Java microservice
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def verify_blockchain(self, block_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ask Java service to verify blockchain block.

        Args:
            block_data: Block data to verify

        Returns:
            Verification result from Java service

        Raises:
            JavaBridgeError: If verification fails
        """
        try:
            response = requests.post(
                f"{self.base_url}/verify",
                json={"block": block_data},
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            logger.error(f"Java verification failed: {e}")
            raise JavaBridgeError(f"Blockchain verification failed: {e}") from e

    def get_timezone_info(self, region: Optional[str] = None) -> Dict[str, Any]:
        """
        Get timezone information from Java service.

        Args:
            region: Optional timezone region (e.g., 'Asia/Kolkata')

        Returns:
            Timezone info from Java service

        Raises:
            JavaBridgeError: If request fails
        """
        try:
            params = {}
            if region:
                params["region"] = region

            response = requests.get(
                f"{self.base_url}/timezone",
                params=params,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            logger.error(f"Timezone request failed: {e}")
            raise JavaBridgeError(f"Timezone request failed: {e}") from e

    def translate(
        self,
        text: str,
        lang: str = "en"
    ) -> Dict[str, Any]:
        """
        Translate text using Java service.

        Args:
            text: Text to translate
            lang: Target language code

        Returns:
            Translation result from Java service

        Raises:
            JavaBridgeError: If request fails
        """
        try:
            params = {"text": text, "lang": lang}
            response = requests.get(
                f"{self.base_url}/translate",
                params=params,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            logger.error(f"Translation request failed: {e}")
            raise JavaBridgeError(f"Translation request failed: {e}") from e
