package com.blocksharecloud.handler;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.blocksharecloud.Main;
import com.blocksharecloud.service.TimezoneService;

import java.io.IOException;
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
            // Parse query parameters
            Map<String, String> params = parseQueryParams(exchange.getRequestURI().getRawQuery());
            String region = params.getOrDefault("region", "UTC");

            // Get timezone info
            String response = timezoneService.getTimezoneInfo(region);

            Main.sendJson(exchange, response, 200);
        } catch (IllegalArgumentException | IOException e) {
            Main.sendJson(exchange,
                    "{\"timezone\": \"UTC\", \"datetime\": \"" + 
                    java.time.ZonedDateTime.now(java.time.ZoneId.of("UTC"))
                            .format(java.time.format.DateTimeFormatter.ISO_OFFSET_DATE_TIME) + 
                    "\"}",
                    200);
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
