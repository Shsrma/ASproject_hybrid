package com.blocksharecloud.service;

/**
 * Service for translation operations.
 */
public class TranslationService {

    /**
     * Translate text to target language.
     *
     * @param text Text to translate
     * @param lang Target language code
     * @return JSON response with translated text
     */
    public String translate(String text, String lang) {
        try {
            // This is a placeholder - implement actual translation logic
            // or call a translation API
            return String.format(
                    "{ \"text\": \"%s\", \"lang\": \"%s\", \"translated\": \"%s\" }",
                    escapeJson(text),
                    lang,
                    escapeJson(text) // Placeholder: return original text
            );
        } catch (Exception e) {
            return "{ \"error\": \"Translation failed: " + e.getMessage() + "\" }";
        }
    }

    /**
     * Escape JSON special characters.
     *
     * @param text Text to escape
     * @return Escaped text safe for JSON
     */
    private String escapeJson(String text) {
        return text
                .replace("\\", "\\\\")
                .replace("\"", "\\\"")
                .replace("\n", "\\n")
                .replace("\r", "\\r")
                .replace("\t", "\\t");
    }
}
