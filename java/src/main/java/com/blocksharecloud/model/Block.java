package com.blocksharecloud.model;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.blocksharecloud.jsoncanon.PythonCanonicalJson;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/**
 * A single blockchain block, mirroring {@code Block} in
 * {@code python/blocksharecloud/core/blockchain.py}.
 *
 * <p>The hash is computed over exactly {@code {index, timestamp, data,
 * previous_hash}} (never including the block's own {@code hash} field),
 * serialized with {@link PythonCanonicalJson#dumps}, and hashed with
 * SHA-256 - identical to the Python implementation's
 * {@code Block.calculate_hash()}.
 */
public final class Block {

    private final long index;
    private final double timestamp;
    private final JsonNode data;
    private final String previousHash;
    private final String storedHash;

    public Block(long index, double timestamp, JsonNode data, String previousHash, String storedHash) {
        this.index = index;
        this.timestamp = timestamp;
        this.data = data;
        this.previousHash = previousHash;
        this.storedHash = storedHash;
    }

    public long getIndex() {
        return index;
    }

    public double getTimestamp() {
        return timestamp;
    }

    public JsonNode getData() {
        return data;
    }

    public String getPreviousHash() {
        return previousHash;
    }

    public String getStoredHash() {
        return storedHash;
    }

    /** The exact string that gets SHA-256 hashed - exposed for diagnostics/tests. */
    public String canonicalPayload() {
        ObjectNode payload = JsonNodeFactory.instance.objectNode();
        payload.put("index", index);
        // Timestamp is always written as a floating-point node so it is
        // formatted via PythonCanonicalJson's double formatter (matching
        // Python's float timestamps), never as an integral node even when
        // the value happens to be a whole number.
        payload.put("timestamp", timestamp);
        payload.set("data", data);
        payload.put("previous_hash", previousHash);
        return PythonCanonicalJson.dumps(payload);
    }

    /** Recompute this block's hash independently of whatever is stored in {@link #getStoredHash()}. */
    public String calculateHash() {
        String canonical = canonicalPayload();
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hashBytes = digest.digest(canonical.getBytes(StandardCharsets.UTF_8));
            StringBuilder hex = new StringBuilder(hashBytes.length * 2);
            for (byte b : hashBytes) {
                hex.append(String.format("%02x", b));
            }
            return hex.toString();
        } catch (NoSuchAlgorithmException e) {
            // SHA-256 is guaranteed available on every standard JVM.
            throw new IllegalStateException("SHA-256 algorithm unavailable", e);
        }
    }
}
