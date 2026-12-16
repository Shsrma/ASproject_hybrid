package com.blocksharecloud.jsoncanon;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.Iterator;
import java.util.Map;
import java.util.TreeMap;

/**
 * Produces the exact same bytes that Python's
 * {@code json.dumps(obj, sort_keys=True)} would produce for an equivalent
 * value, which is this project's canonical block-hashing representation
 * (see {@code Block.calculate_hash()} in
 * {@code python/blocksharecloud/core/blockchain.py}).
 *
 * <p>This is deliberately NOT the output of any general-purpose JSON
 * library's default serializer: no library's default formatting is
 * guaranteed to match another language's byte-for-byte, and a single
 * differing byte (a missing space after a colon, a different float
 * representation, different key order, a non-escaped Unicode character)
 * produces a completely different SHA-256 hash. Every formatting choice
 * below was verified against real Python output, not assumed:
 *
 * <ul>
 *   <li>Object keys are sorted by Unicode code point ({@code sort_keys=True}).</li>
 *   <li>Item/key separators are {@code ", "} and {@code ": "} (Python's
 *       default when {@code indent} is not given).</li>
 *   <li>Non-ASCII characters are escaped as {@code \ uXXXX} (lowercase hex),
 *       including surrogate-pair escaping for characters outside the BMP -
 *       Python's default {@code ensure_ascii=True} behavior.</li>
 *   <li>Integral JSON numbers are emitted as plain decimal digits.</li>
 *   <li>Floating-point JSON numbers are emitted using Python's {@code repr()}
 *       algorithm: the shortest decimal string that round-trips to the same
 *       double, in fixed notation when the decimal exponent is in
 *       {@code (-4, 16]} and in scientific notation (lowercase {@code e},
 *       explicit sign, exponent zero-padded to at least 2 digits) otherwise.</li>
 * </ul>
 */
public final class PythonCanonicalJson {

    private PythonCanonicalJson() {
    }

    /** Serialize a JSON tree to Python's canonical {@code json.dumps(obj, sort_keys=True)} form. */
    public static String dumps(JsonNode node) {
        StringBuilder sb = new StringBuilder();
        write(node, sb);
        return sb.toString();
    }

    private static void write(JsonNode node, StringBuilder sb) {
        if (node == null || node.isNull() || node.isMissingNode()) {
            sb.append("null");
        } else if (node.isObject()) {
            writeObject((ObjectNode) node, sb);
        } else if (node.isArray()) {
            writeArray((ArrayNode) node, sb);
        } else if (node.isBoolean()) {
            sb.append(node.booleanValue() ? "true" : "false");
        } else if (node.isTextual()) {
            writeString(node.textValue(), sb);
        } else if (node.isIntegralNumber()) {
            // IntNode/LongNode/BigIntegerNode/ShortNode - plain decimal digits,
            // matching how Python serializes an int with no decimal point.
            if (node.isBigInteger()) {
                sb.append(node.bigIntegerValue().toString());
            } else {
                sb.append(node.longValue());
            }
        } else if (node.isFloatingPointNumber() || node.isNumber()) {
            sb.append(formatDouble(node.doubleValue()));
        } else {
            throw new IllegalArgumentException(
                    "Unsupported JSON node type for canonical serialization: " + node.getNodeType());
        }
    }

    private static void writeObject(ObjectNode node, StringBuilder sb) {
        // TreeMap<String, ...> sorts keys by natural String ordering (UTF-16
        // code unit comparison), matching Python's codepoint-based sort for
        // every key actually used in this project's block/data payloads
        // (plain ASCII field names).
        TreeMap<String, JsonNode> sorted = new TreeMap<>();
        Iterator<Map.Entry<String, JsonNode>> fields = node.fields();
        while (fields.hasNext()) {
            Map.Entry<String, JsonNode> entry = fields.next();
            sorted.put(entry.getKey(), entry.getValue());
        }

        sb.append('{');
        boolean first = true;
        for (Map.Entry<String, JsonNode> entry : sorted.entrySet()) {
            if (!first) {
                sb.append(", ");
            }
            first = false;
            writeString(entry.getKey(), sb);
            sb.append(": ");
            write(entry.getValue(), sb);
        }
        sb.append('}');
    }

    private static void writeArray(ArrayNode node, StringBuilder sb) {
        sb.append('[');
        for (int i = 0; i < node.size(); i++) {
            if (i > 0) {
                sb.append(", ");
            }
            write(node.get(i), sb);
        }
        sb.append(']');
    }

    /** Escape a string exactly as Python's {@code json.dumps(..., ensure_ascii=True)} would. */
    static void writeString(String s, StringBuilder sb) {
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"':
                    sb.append("\\\"");
                    break;
                case '\\':
                    sb.append("\\\\");
                    break;
                case '\n':
                    sb.append("\\n");
                    break;
                case '\r':
                    sb.append("\\r");
                    break;
                case '\t':
                    sb.append("\\t");
                    break;
                case '\b':
                    sb.append("\\b");
                    break;
                case '\f':
                    sb.append("\\f");
                    break;
                default:
                    // Python's ensure_ascii escapes everything outside the
                    // printable-ASCII range 0x20-0x7e, including 0x7f (DEL).
                    // Java strings are UTF-16, so iterating char-by-char
                    // already yields the same surrogate-pair escaping for
                    // characters outside the Basic Multilingual Plane that
                    // CPython's encoder produces.
                    if (c < 0x20 || c > 0x7e) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        sb.append('"');
    }

    /**
     * Format a double exactly as Python's {@code repr(float)} / default
     * {@code json.dumps} float encoding would.
     */
    static String formatDouble(double d) {
        if (Double.isNaN(d)) {
            return "NaN";
        }
        if (Double.isInfinite(d)) {
            return d > 0 ? "Infinity" : "-Infinity";
        }

        boolean negative = (Double.doubleToRawLongBits(d) < 0);
        if (d == 0.0) {
            return negative ? "-0.0" : "0.0";
        }

        double abs = Math.abs(d);
        // Double.toString(abs) is Java's own shortest round-trip digit
        // string, just in Java's notation/threshold - BigDecimal parsing +
        // stripTrailingZeros() recovers the minimal digit sequence and its
        // true decimal-point position, which is then re-rendered using
        // Python's own fixed-vs-scientific threshold below.
        BigDecimal bd = new BigDecimal(Double.toString(abs)).stripTrailingZeros();
        BigInteger unscaled = bd.unscaledValue().abs();
        String digits = unscaled.toString();
        int decpt = digits.length() - bd.scale();

        String body;
        if (decpt > -4 && decpt <= 16) {
            if (decpt <= 0) {
                StringBuilder fsb = new StringBuilder("0.");
                for (int i = 0; i < -decpt; i++) {
                    fsb.append('0');
                }
                fsb.append(digits);
                body = fsb.toString();
            } else if (decpt >= digits.length()) {
                StringBuilder fsb = new StringBuilder(digits);
                for (int i = 0; i < decpt - digits.length(); i++) {
                    fsb.append('0');
                }
                fsb.append(".0");
                body = fsb.toString();
            } else {
                body = digits.substring(0, decpt) + "." + digits.substring(decpt);
            }
        } else {
            String mantissa = digits.length() == 1 ? digits : digits.charAt(0) + "." + digits.substring(1);
            int exp = decpt - 1;
            String sign = exp < 0 ? "-" : "+";
            int absExp = Math.abs(exp);
            String expStr = absExp < 10 ? "0" + absExp : String.valueOf(absExp);
            body = mantissa + "e" + sign + expStr;
        }

        return negative ? "-" + body : body;
    }
}
