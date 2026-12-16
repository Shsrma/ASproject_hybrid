package com.blocksharecloud.handler;

import com.blocksharecloud.Main;
import com.blocksharecloud.model.VerificationResult;
import com.blocksharecloud.service.BlockVerificationService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;

import java.io.IOException;
import java.io.InputStream;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Handler for blockchain verification requests.
 *
 * <p>Accepts a JSON body shaped as either:
 * <pre>{"block": { index, timestamp, data, previous_hash, hash }}</pre>
 * to verify a single block's own hash integrity (the shape the Flask
 * backend sends after creating a new block), or:
 * <pre>{"chain": [ {block}, {block}, ... ]}</pre>
 * to verify an entire persisted ledger - genesis validity, index
 * sequencing, previous-hash linkage, and every block's hash.
 *
 * <p>HTTP status codes are deliberately distinct for different failure
 * categories, per this project's API contract:
 * <ul>
 *   <li>{@code 200} - the verification request was processed; the JSON
 *       body's {@code valid} field reports whether the block/chain itself
 *       is valid. An invalid blockchain is still a successful HTTP
 *       response - the request was handled correctly, it just found
 *       tampering.</li>
 *   <li>{@code 400} - the request body was not valid JSON, or did not
 *       contain a recognized {@code block}/{@code chain} payload.</li>
 *   <li>{@code 405} - wrong HTTP method.</li>
 *   <li>{@code 500} - an unexpected internal error. No stack trace,
 *       exception class name, or filesystem path is ever included in the
 *       response body; full detail goes to the server log only.</li>
 * </ul>
 */
public class VerifyHandler implements HttpHandler {

    private static final Logger LOGGER = Logger.getLogger(VerifyHandler.class.getName());
    private static final int MAX_REQUEST_BYTES = 10 * 1024 * 1024; // 10MB

    private final BlockVerificationService verificationService;
    private final ObjectMapper objectMapper;

    public VerifyHandler() {
        this.verificationService = new BlockVerificationService();
        this.objectMapper = new ObjectMapper();
    }

    @Override
    public void handle(HttpExchange exchange) throws IOException {
        try {
            if (!"POST".equals(exchange.getRequestMethod())) {
                sendError(exchange, 405, "Method not allowed");
                return;
            }

            byte[] body;
            try {
                body = readAllBounded(exchange.getRequestBody(), MAX_REQUEST_BYTES);
            } catch (RequestTooLargeException e) {
                sendError(exchange, 413, "Request body too large");
                return;
            }

            JsonNode root;
            try {
                root = objectMapper.readTree(body);
            } catch (IOException e) {
                sendError(exchange, 400, "Malformed JSON request body");
                return;
            }

            if (root == null || !root.isObject()) {
                sendError(exchange, 400, "Request body must be a JSON object");
                return;
            }

            VerificationResult result;
            if (root.has("chain")) {
                result = verificationService.verifyChain(root.get("chain"));
            } else if (root.has("block")) {
                result = verificationService.verifyBlock(root.get("block"));
            } else {
                sendError(exchange, 400, "Request must contain a 'block' or 'chain' field");
                return;
            }

            sendResult(exchange, result);
        } catch (Exception e) {
            // Never leak exception details (message, class, stack trace, or
            // any filesystem path) to the client - log full detail server-side only.
            LOGGER.log(Level.SEVERE, "Unexpected error handling /verify request", e);
            sendError(exchange, 500, "Internal server error");
        }
    }

    private void sendResult(HttpExchange exchange, VerificationResult result) throws IOException {
        ObjectNode response = objectMapper.createObjectNode();
        response.put("healthy", true);
        response.put("valid", result.isValid());
        response.put("blocks_checked", result.getBlocksChecked());
        if (result.getFirstInvalidIndex() != null) {
            response.put("first_invalid_index", result.getFirstInvalidIndex());
        } else {
            response.putNull("first_invalid_index");
        }
        if (result.getReason() != null) {
            response.put("reason", result.getReason());
        } else {
            response.putNull("reason");
        }
        Main.sendJson(exchange, objectMapper.writeValueAsString(response), 200);
    }

    private void sendError(HttpExchange exchange, int status, String message) throws IOException {
        ObjectNode response = objectMapper.createObjectNode();
        response.put("healthy", status != 500);
        response.put("valid", false);
        response.put("error", message);
        Main.sendJson(exchange, objectMapper.writeValueAsString(response), status);
    }

    private static byte[] readAllBounded(InputStream in, int maxBytes) throws IOException {
        java.io.ByteArrayOutputStream buffer = new java.io.ByteArrayOutputStream();
        byte[] chunk = new byte[8192];
        int total = 0;
        int read;
        while ((read = in.read(chunk)) != -1) {
            total += read;
            if (total > maxBytes) {
                throw new RequestTooLargeException();
            }
            buffer.write(chunk, 0, read);
        }
        return buffer.toByteArray();
    }

    private static final class RequestTooLargeException extends IOException {
    }
}
