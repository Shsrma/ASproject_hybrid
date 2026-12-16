package com.blocksharecloud.handler;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

/**
 * Real HTTP-level tests against a live embedded server instance (not a
 * mocked handler) - proves the actual request/response bytes on the wire
 * match this service's documented API contract.
 */
public class VerifyHandlerIntegrationTest {

    private HttpServer server;
    private int port;
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    private final ObjectMapper mapper = new ObjectMapper();

    @Before
    public void startServer() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/verify", new VerifyHandler());
        server.setExecutor(null);
        server.start();
        port = server.getAddress().getPort();
    }

    @After
    public void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    private HttpResponse<String> post(String body) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:" + port + "/verify"))
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8))
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    @Test
    public void validSingleBlockReturns200WithValidTrue() throws Exception {
        // A genuinely self-consistent block: hash recomputed to match.
        String dataJson = "{\"message\":\"hello\"}";
        JsonNode dataNode = mapper.readTree(dataJson);
        com.blocksharecloud.model.Block block = new com.blocksharecloud.model.Block(
                0, 1700000000.0, dataNode, "0", null);
        String realHash = block.calculateHash();

        String body = "{\"block\": {\"index\":0,\"timestamp\":1700000000.0,\"data\":" + dataJson
                + ",\"previous_hash\":\"0\",\"hash\":\"" + realHash + "\"}}";

        HttpResponse<String> response = post(body);

        assertEquals(200, response.statusCode());
        JsonNode json = mapper.readTree(response.body());
        assertTrue(json.get("valid").asBoolean());
        assertEquals("application/json; charset=utf-8", response.headers().firstValue("Content-Type").orElse(""));
    }

    @Test
    public void tamperedBlockReturns200WithValidFalse() throws Exception {
        String body = "{\"block\": {\"index\":0,\"timestamp\":1700000000.0,"
                + "\"data\":{\"message\":\"hello\"},\"previous_hash\":\"0\","
                + "\"hash\":\"" + "0".repeat(64) + "\"}}";

        HttpResponse<String> response = post(body);

        assertEquals(200, response.statusCode());
        JsonNode json = mapper.readTree(response.body());
        assertFalse(json.get("valid").asBoolean());
        assertTrue(json.has("reason"));
        assertFalse(json.get("reason").isNull());
    }

    @Test
    public void malformedJsonReturns400() throws Exception {
        HttpResponse<String> response = post("{ this is not json");

        assertEquals(400, response.statusCode());
        JsonNode json = mapper.readTree(response.body());
        assertFalse(json.get("valid").asBoolean());
    }

    @Test
    public void missingBlockAndChainKeysReturns400() throws Exception {
        HttpResponse<String> response = post("{\"unrelated\": 1}");

        assertEquals(400, response.statusCode());
    }

    @Test
    public void getMethodReturns405() throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:" + port + "/verify"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());

        assertEquals(405, response.statusCode());
    }

    @Test
    public void responseNeverContainsStackTraceOrFilesystemPaths() throws Exception {
        // Force an edge case (non-object body) and confirm no internal
        // detail leaks into the response.
        HttpResponse<String> response = post("12345");

        assertEquals(400, response.statusCode());
        String bodyText = response.body();
        assertFalse(bodyText.contains("Exception"));
        assertFalse(bodyText.toLowerCase().contains("at com.blocksharecloud"));
        assertFalse(bodyText.contains(":\\"));
    }

    @Test
    public void chainModeValidatesFullChain() throws Exception {
        JsonNode genesisData = mapper.readTree("{\"message\":\"Genesis Block\"}");
        com.blocksharecloud.model.Block genesis = new com.blocksharecloud.model.Block(
                0, 1700000000.0, genesisData, "0", null);
        String genesisHash = genesis.calculateHash();

        String chain = "[{\"index\":0,\"timestamp\":1700000000.0,\"data\":{\"message\":\"Genesis Block\"},"
                + "\"previous_hash\":\"0\",\"hash\":\"" + genesisHash + "\"}]";
        String body = "{\"chain\": " + chain + "}";

        HttpResponse<String> response = post(body);

        assertEquals(200, response.statusCode());
        JsonNode json = mapper.readTree(response.body());
        assertTrue(json.get("valid").asBoolean());
        assertEquals(1, json.get("blocks_checked").asInt());
    }
}
