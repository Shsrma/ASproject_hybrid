package com.blocksharecloud.handler;

import com.blocksharecloud.Main;
import com.blocksharecloud.service.BlockVerificationService;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;

/**
 * Handler for blockchain verification requests.
 */
public class VerifyHandler implements HttpHandler {

    private final BlockVerificationService verificationService;

    public VerifyHandler() {
        this.verificationService = new BlockVerificationService();
    }

    @Override
    public void handle(HttpExchange exchange) throws IOException {
        if (!exchange.getRequestMethod().equals("POST")) {
            Main.sendJson(exchange, "{\"error\": \"Method not allowed\"}", 405);
            return;
        }

        try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(exchange.getRequestBody()))) {
            // Read request body
            String requestBody = reader
                    .lines()
                    .reduce("", (a, b) -> a + b);

            // Verify blockchain data
            String response = verificationService.verify(requestBody);

            Main.sendJson(exchange, response, 200);
        } catch (IOException | RuntimeException e) {
            Main.sendJson(exchange,
                    "{\"error\": \"Verification failed: " + e.getMessage() + "\"}",
                    500);
        }
    }
}
