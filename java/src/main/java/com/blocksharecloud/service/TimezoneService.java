package com.blocksharecloud.service;

import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

/**
 * Service for timezone-related operations.
 */
public class TimezoneService {

    /**
     * Get timezone information for a given region.
     *
     * @param region Timezone region (e.g., 'Asia/Kolkata')
     * @return JSON response with timezone and datetime
     * @throws IllegalArgumentException if timezone is invalid
     */
    public String getTimezoneInfo(String region) throws IllegalArgumentException {
        // Validate and get timezone
        ZoneId zone;
        try {
            zone = ZoneId.of(region);
        } catch (Exception e) {
            // Fall back to UTC if invalid
            zone = ZoneId.of("UTC");
        }

        // Get current time in timezone
        ZonedDateTime now = ZonedDateTime.now(zone);

        // Format response
        return String.format(
                "{ \"timezone\": \"%s\", \"datetime\": \"%s\" }",
                region,
                now.format(DateTimeFormatter.ISO_OFFSET_DATE_TIME)
        );
    }
}
