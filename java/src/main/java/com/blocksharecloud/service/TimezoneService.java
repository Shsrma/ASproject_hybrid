package com.blocksharecloud.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

/**
 * Service for timezone-related operations.
 */
public class TimezoneService {

    private static final ObjectMapper OBJECT_MAPPER = new ObjectMapper();

    /**
     * Get timezone information for a given region.
     *
     * @param region Timezone region (e.g., 'Asia/Kolkata')
     * @return JSON response with timezone and datetime
     * @throws IllegalArgumentException if JSON serialization fails
     */
    public String getTimezoneInfo(String region) throws IllegalArgumentException {
        ZoneId zone;
        if (region == null || region.isBlank()) {
            zone = ZoneId.of("UTC");
        } else {
            try {
                zone = ZoneId.of(region.trim());
            } catch (Exception e) {
                // Fall back to UTC if invalid
                zone = ZoneId.of("UTC");
            }
        }

        ZonedDateTime now = ZonedDateTime.now(zone);
        ObjectNode node = OBJECT_MAPPER.createObjectNode();
        node.put("timezone", zone.getId());
        node.put("datetime", now.format(DateTimeFormatter.ISO_OFFSET_DATE_TIME));
        try {
            return OBJECT_MAPPER.writeValueAsString(node);
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException("Failed to serialize timezone response", e);
        }
    }
}
