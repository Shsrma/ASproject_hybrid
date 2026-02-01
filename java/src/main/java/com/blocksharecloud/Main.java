package com.blocksharecloud;

import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.HttpExchange;
import com.blocksharecloud.handler.VerifyHandler;
import com.blocksharecloud.handler.TimezoneHandler;
import com.blocksharecloud.handler.TranslationHandler;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

/**
 * Main entry point for BlockShareCloud Java microservice.
 * 
 * Provides HTTP API endpoints for:
 * - /verify: Blockchain verification
 * - /timezone: Timezone information
 * - /translate: Text translation
 */
public class Main {

    private static final int DEFAULT_PORT = 9000;
    private static final int THREAD_POOL_SIZE = 10;

    public static void main(String[] args) throws Exception {
        // Allow restricted headers for Java 25+ compatibility
        System.setProperty("sun.net.http.allowRestrictedHeaders", "true");

        int port = Integer.parseInt(System.getenv().getOrDefault("JAVA_PORT", String.valueOf(DEFAULT_PORT)));

        // Create HTTP server
        HttpServer server = HttpServer.create(new InetSocketAddress("0.0.0.0", port), 0);

        // Register request handlers
        server.createContext("/verify", new VerifyHandler());
        server.createContext("/timezone", new TimezoneHandler());
        server.createContext("/translate", new TranslationHandler());

        // Health check endpoint
        server.createContext("/health", exchange -> {
            sendJson(exchange, "{ \"status\": \"healthy\" }", 200);
        });

        // Set up thread pool
        server.setExecutor(Executors.newFixedThreadPool(THREAD_POOL_SIZE));

        // Start server
        server.start();
        System.out.println("BlockShareCloud Java microservice started on http://0.0.0.0:" + port);
        System.out.println("Endpoints:");
        System.out.println("  - POST /verify    : Verify blockchain block");
        System.out.println("  - GET  /timezone  : Get timezone information");
        System.out.println("  - GET  /translate : Translate text");
        System.out.println("  - GET  /health    : Health check");
    }

    /**
     * Send JSON response with appropriate headers.
     *
     * @param exchange HTTP exchange
     * @param json JSON response body
     * @param status HTTP status code
     * @throws IOException if I/O error occurs
     */
    public static void sendJson(HttpExchange exchange, String json, int status) throws IOException {
        exchange.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        exchange.getResponseHeaders().set("Access-Control-Allow-Origin", "*");
        exchange.getResponseHeaders().set("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
        exchange.getResponseHeaders().set("Access-Control-Allow-Headers", "Content-Type");

        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(status, bytes.length);

        try (OutputStream os = exchange.getResponseBody()) {
            os.write(bytes);
            os.flush();
        }
    }
}
