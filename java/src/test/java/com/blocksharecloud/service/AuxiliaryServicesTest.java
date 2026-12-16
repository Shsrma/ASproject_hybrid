package com.blocksharecloud.service;

import com.blocksharecloud.handler.TimezoneHandler;
import com.blocksharecloud.handler.TranslationHandler;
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
import java.time.Duration;

import static org.junit.Assert.assertEquals;

/**
 * Regression tests for Timezone and Translation handlers and JSON escaping.
 */
public class AuxiliaryServicesTest {

    private HttpServer server;
    private int port;
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    private final ObjectMapper mapper = new ObjectMapper();

    @Before
    public void startServer() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/timezone", new TimezoneHandler());
        server.createContext("/translate", new TranslationHandler());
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

    @Test
    public void timezoneDecodesUrlEncodedRegion() throws Exception {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:" + port + "/timezone?region=Asia%2FKolkata"))
                .GET()
                .build();
        HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, resp.statusCode());
        JsonNode json = mapper.readTree(resp.body());
        assertEquals("Asia/Kolkata", json.get("timezone").asText());
    }

    @Test
    public void timezoneFallsBackSafelyOnInvalidOrQuotedRegion() throws Exception {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:" + port + "/timezone?region=Bad%22Zone"))
                .GET()
                .build();
        HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, resp.statusCode());
        JsonNode json = mapper.readTree(resp.body());
        assertEquals("UTC", json.get("timezone").asText());
    }

    @Test
    public void translationEscapesQuotesInTextAndLang() throws Exception {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(
                        "http://127.0.0.1:" + port + "/translate?text=hi%22there&lang=en%22x"))
                .GET()
                .build();
        HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, resp.statusCode());
        JsonNode json = mapper.readTree(resp.body());
        assertEquals("hi\"there", json.get("text").asText());
        assertEquals("en\"x", json.get("lang").asText());
    }
}
