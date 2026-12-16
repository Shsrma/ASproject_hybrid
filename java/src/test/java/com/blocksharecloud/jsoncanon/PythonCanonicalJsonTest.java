package com.blocksharecloud.jsoncanon;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.Test;

import static org.junit.Assert.assertEquals;

/**
 * Verifies {@link PythonCanonicalJson} against exact, hand-verified output
 * from a real Python {@code json.dumps(obj, sort_keys=True)} call (see the
 * expected strings below - each was produced by running the equivalent
 * Python dict through the actual CPython json encoder, not derived from
 * assumptions about its behavior).
 */
public class PythonCanonicalJsonTest {

    private final ObjectMapper mapper = new ObjectMapper();

    private JsonNode tree(String json) throws Exception {
        return mapper.readTree(json);
    }

    @Test
    public void sortsKeysAndUsesCommaSpaceColonSpaceSeparators() throws Exception {
        JsonNode node = tree("{\"timestamp\": 0, \"index\": 0, \"previous_hash\": \"0\", "
                + "\"data\": {\"message\": \"Genesis Block\"}}");

        String result = PythonCanonicalJson.dumps(node);

        assertEquals(
                "{\"data\": {\"message\": \"Genesis Block\"}, \"index\": 0, "
                        + "\"previous_hash\": \"0\", \"timestamp\": 0}",
                result);
    }

    @Test
    public void sortsNestedObjectKeysRecursively() throws Exception {
        JsonNode node = tree("{\"nested\": {\"z\": 1, \"a\": 2}}");

        assertEquals("{\"nested\": {\"a\": 2, \"z\": 1}}", PythonCanonicalJson.dumps(node));
    }

    @Test
    public void escapesNonAsciiAsLowercaseUnicodeEscapes() throws Exception {
        // Python: json.dumps({"file_name": "tëst üñíçødé.txt"})
        JsonNode node = tree("{\"file_name\": \"t\\u00ebst \\u00fc\\u00f1\\u00ed\\u00e7\\u00f8d\\u00e9.txt\"}");

        assertEquals(
                "{\"file_name\": \"t\\u00ebst \\u00fc\\u00f1\\u00ed\\u00e7\\u00f8d\\u00e9.txt\"}",
                PythonCanonicalJson.dumps(node));
    }

    @Test
    public void escapesAstralCharactersAsSurrogatePairs() throws Exception {
        // Python: json.dumps({"emoji": "\U0001F600"}) -> '{"emoji": "\\ud83d\\ude00"}'
        JsonNode node = mapper.createObjectNode().put("emoji", "😀");

        assertEquals("{\"emoji\": \"\\ud83d\\ude00\"}", PythonCanonicalJson.dumps(node));
    }

    @Test
    public void escapesControlCharactersAndQuotesAndBackslashes() throws Exception {
        JsonNode node = mapper.createObjectNode().put("s", "a\"b\\c\nd\te\rf\bg\fhi");

        // Python: json.dumps({"s": 'a"b\\c\nd\te\rf\x08g\x0chi'})
        // -> '{"s": "a\\"b\\\\c\\nd\\te\\rf\\bg\\fhi"}'
        assertEquals(
                "{\"s\": \"a\\\"b\\\\c\\nd\\te\\rf\\bg\\fhi\"}",
                PythonCanonicalJson.dumps(node));
    }

    @Test
    public void formatsIntegersAsPlainDigitsWithoutDecimalPoint() throws Exception {
        JsonNode node = mapper.createObjectNode().put("index", 42L);
        assertEquals("{\"index\": 42}", PythonCanonicalJson.dumps(node));
    }

    @Test
    public void formatsIntegralFloatWithTrailingPointZero() {
        assertEquals("1765900123.0", PythonCanonicalJson.formatDouble(1765900123.0));
    }

    @Test
    public void formatsFractionalTimestampMatchingPythonRepr() {
        assertEquals("1765900123.456789", PythonCanonicalJson.formatDouble(1765900123.456789));
    }

    @Test
    public void formatsSmallFractionInFixedNotation() {
        assertEquals("0.1", PythonCanonicalJson.formatDouble(0.1));
        assertEquals("0.0001", PythonCanonicalJson.formatDouble(0.0001));
    }

    @Test
    public void formatsVerySmallOrLargeValuesInScientificNotation() {
        assertEquals("1e-05", PythonCanonicalJson.formatDouble(0.00001));
        assertEquals("1e+16", PythonCanonicalJson.formatDouble(1e16));
        assertEquals("1e+17", PythonCanonicalJson.formatDouble(1e17));
    }

    @Test
    public void formatsManySignificantDigitsExactly() {
        assertEquals("3.14159265358979", PythonCanonicalJson.formatDouble(3.14159265358979));
    }

    @Test
    public void formatsNegativeZeroAndZero() {
        assertEquals("0.0", PythonCanonicalJson.formatDouble(0.0));
        assertEquals("-0.0", PythonCanonicalJson.formatDouble(-0.0));
    }

    @Test
    public void handlesNullBooleanAndEmptyContainers() throws Exception {
        JsonNode node = tree("{\"a\": null, \"b\": true, \"c\": false, \"d\": [], \"e\": {}}");

        assertEquals(
                "{\"a\": null, \"b\": true, \"c\": false, \"d\": [], \"e\": {}}",
                PythonCanonicalJson.dumps(node));
    }

    @Test
    public void reproducesFullGenesisBlockHashInput() throws Exception {
        // Exact Python reference: json.dumps({"index": 0, "timestamp": 1765900123.456789,
        //   "data": {"message": "Genesis Block"}, "previous_hash": "0"}, sort_keys=True)
        JsonNode node = tree("{\"index\": 0, \"timestamp\": 1765900123.456789, "
                + "\"data\": {\"message\": \"Genesis Block\"}, \"previous_hash\": \"0\"}");

        assertEquals(
                "{\"data\": {\"message\": \"Genesis Block\"}, \"index\": 0, "
                        + "\"previous_hash\": \"0\", \"timestamp\": 1765900123.456789}",
                PythonCanonicalJson.dumps(node));
    }
}
