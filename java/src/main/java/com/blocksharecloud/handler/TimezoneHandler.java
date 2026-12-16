package com.blocksharecloud.handler;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.blocksharecloud.Main;
import com.blocksharecloud.service.TimezoneService;

import java.io.IOException;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

/**
 * Handler for timezone information requests.
 */
public class TimezoneHandler implements HttpHandler {

    private final TimezoneService timezoneService;

    public TimezoneHandler() {
        this.timezoneService = new TimezoneService();
    }

    @Override
    public void handle(HttpExchange exchange) throws IOException {
        try {
            Map<String, String> params = parseQueryParams(exchange.getRequestURI().getRawQuery());
            String region = params.get("region");
            if (region == null || region.isBlank()) {
                region = "UTC";
            }

            String response = timezoneService.getTimezoneInfo(region);
            Main.sendJson(exchange, response, 200);
        } catch (IllegalArgumentException | IOException e) {
            Main.sendJson(exchange,
                    "{\"timezone\":\"UTC\",\"datetime\":\""
                    + java.time.ZonedDateTime.now(java.time.ZoneId.of("UTC"))
                            .format(java.time.format.DateTimeFormatter.ISO_OFFSET_DATE_TIME)
                    + "\"}",
                    200);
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
