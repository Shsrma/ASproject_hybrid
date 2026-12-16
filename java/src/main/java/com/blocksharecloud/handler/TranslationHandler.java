package com.blocksharecloud.handler;

import com.blocksharecloud.Main;
import com.blocksharecloud.service.TranslationService;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import java.io.IOException;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

/**
 * Handler for translation requests.
 */
public class TranslationHandler implements HttpHandler {

    private final TranslationService translationService;

    public TranslationHandler() {
        this.translationService = new TranslationService();
    }

    @Override
    public void handle(HttpExchange exchange) throws IOException {
        try {
            Map<String, String> params = parseQueryParams(exchange.getRequestURI().getRawQuery());
            String text = params.getOrDefault("text", "Hello");
            String lang = params.getOrDefault("lang", "en");

            String response = translationService.translate(text, lang);
            Main.sendJson(exchange, response, 200);
        } catch (IOException | RuntimeException e) {
            Main.sendJson(exchange, "{\"error\":\"Translation request failed\"}", 500);
        }
    }

    private Map<String, String> parseQueryParams(String query) {
        Map<String, String> params = new HashMap<>();
        if (query != null && !query.isEmpty()) {
            for (String param : query.split("&")) {
                String[] pair = param.split("=", 2);
                if (pair.length == 2) {
                    try {
                        String key = URLDecoder.decode(pair[0], StandardCharsets.UTF_8);
                        String val = URLDecoder.decode(pair[1], StandardCharsets.UTF_8);
                        params.put(key, val);
                    } catch (IllegalArgumentException ignored) {
                        // Ignore malformed percent-encoding and fall back to default
                    }
                }
            }
        }
        return params;
    }
}
