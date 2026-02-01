package com.blocksharecloud.handler;

import com.blocksharecloud.Main;
import com.blocksharecloud.service.TranslationService;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import java.io.IOException;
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
            // Parse query parameters
            Map<String, String> params = parseQueryParams(exchange.getRequestURI().getRawQuery());
            String text = params.getOrDefault("text", "Hello");
            String lang = params.getOrDefault("lang", "en");

            // Translate text
            String response = translationService.translate(text, lang);

            Main.sendJson(exchange, response, 200);
        } catch (IOException | RuntimeException e) {
            Main.sendJson(exchange,
                    "{\"error\": \"Translation request failed: " + e.getMessage() + "\"}",
                    500);
        }
    }

    private Map<String, String> parseQueryParams(String query) {
        Map<String, String> params = new HashMap<>();
        if (query != null) {
            for (String param : query.split("&")) {
                String[] pair = param.split("=");
                if (pair.length == 2) {
                    params.put(pair[0], pair[1]);
                }
            }
        }
        return params;
    }
}
        return params;
    }
}
