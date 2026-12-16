package com.blocksharecloud.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

/**
 * Service for translation operations.
 */
public class TranslationService {

    private static final ObjectMapper OBJECT_MAPPER = new ObjectMapper();

    /**
     * Translate text to target language.
     *
     * @param text Text to translate
     * @param lang Target language code
     * @return JSON response with translated text
     */
    public String translate(String text, String lang) {
        String safeText = text != null ? text : "";
        String safeLang = (lang != null && !lang.isBlank()) ? lang : "en";
        ObjectNode node = OBJECT_MAPPER.createObjectNode();
        node.put("text", safeText);
        node.put("lang", safeLang);
        // Placeholder: return original text until external translation API is configured
        node.put("translated", safeText);
        try {
            return OBJECT_MAPPER.writeValueAsString(node);
        } catch (JsonProcessingException e) {
            return "{\"error\":\"Translation serialization failed\"}";
        }
    }
}
