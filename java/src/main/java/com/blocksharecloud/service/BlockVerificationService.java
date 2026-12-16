package com.blocksharecloud.service;

import com.blocksharecloud.model.Block;
import com.blocksharecloud.model.VerificationResult;
import com.fasterxml.jackson.databind.JsonNode;

import java.util.ArrayList;
import java.util.List;

/**
 * Independent blockchain/block verification.
 *
 * <p>This performs genuine verification - it never trusts a block's stored
 * {@code hash} field, never returns a hardcoded or echoed result, and never
 * delegates the actual integrity decision back to the Python service. Every
 * block's hash is independently recomputed from {@code {index, timestamp,
 * data, previous_hash}} via {@link Block#calculateHash()} (which uses
 * {@link com.blocksharecloud.jsoncanon.PythonCanonicalJson} to reproduce
 * Python's exact {@code json.dumps(..., sort_keys=True)} byte sequence)
 * and compared against the stored value.
 *
 * <p>Two verification modes, matching two different real call sites:
 * <ul>
 *   <li>{@link #verifyBlock(JsonNode)} - verifies a single block's own hash
 *       integrity in isolation. This is what the Flask backend calls after
 *       creating a new block (see {@code JavaBridge.verify_blockchain} /
 *       {@code routes/files.py}): it has no visibility into the rest of the
 *       chain, so it can only confirm that this one block's hash matches
 *       its own contents - which is still genuine, independent
 *       verification, just scoped to one block.</li>
 *   <li>{@link #verifyChain(JsonNode)} - verifies an entire persisted
 *       ledger (a JSON array of blocks): genesis validity, sequential
 *       indexing, previous-hash linkage, and per-block hash recomputation -
 *       reproducing exactly what {@code Blockchain._check_chain} does in
 *       the Python implementation, so a Python-generated ledger and a
 *       tampered copy of it get the same verdict from both languages.</li>
 * </ul>
 */
public final class BlockVerificationService {

    private static final String[] REQUIRED_FIELDS = {"index", "timestamp", "data", "previous_hash", "hash"};

    /** Verify a single block's hash integrity in isolation (no chain context available). */
    public VerificationResult verifyBlock(JsonNode blockNode) {
        Block block;
        try {
            block = parseBlock(blockNode, 0);
        } catch (MalformedBlockException e) {
            return VerificationResult.invalid(0, 0, e.getMessage());
        }

        String recomputed = block.calculateHash();
        if (!recomputed.equals(block.getStoredHash())) {
            return VerificationResult.invalid(
                    0,
                    (int) block.getIndex(),
                    "block hash does not match its recomputed contents (possible tampering)"
            );
        }
        return VerificationResult.valid(1);
    }

    /** Verify an entire chain: genesis validity, index sequencing, hash linkage, and per-block hashes. */
    public VerificationResult verifyChain(JsonNode chainNode) {
        if (chainNode == null || !chainNode.isArray()) {
            return VerificationResult.invalid(0, null, "Payload is not a JSON array of blocks");
        }

        int n = chainNode.size();
        if (n == 0) {
            return VerificationResult.invalid(0, null, "Chain is empty");
        }

        List<Block> chain = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            try {
                chain.add(parseBlock(chainNode.get(i), i));
            } catch (MalformedBlockException e) {
                return VerificationResult.invalid(i, i, e.getMessage());
            }
        }

        Block genesis = chain.get(0);
        if (genesis.getIndex() != 0) {
            return VerificationResult.invalid(0, 0, "genesis block has an invalid index");
        }
        if (!"0".equals(genesis.getPreviousHash())) {
            return VerificationResult.invalid(0, 0, "genesis block has an invalid previous_hash");
        }
        if (!genesis.getData().isObject()) {
            return VerificationResult.invalid(0, 0, "genesis block data has an invalid structure");
        }
        if (!genesis.calculateHash().equals(genesis.getStoredHash())) {
            return VerificationResult.invalid(
                    0, 0, "genesis block hash does not match its contents (possible tampering)");
        }

        for (int i = 1; i < n; i++) {
            Block current = chain.get(i);
            Block previous = chain.get(i - 1);

            if (current.getIndex() != i) {
                return VerificationResult.invalid(
                        i, i, "block " + i + " has an unexpected index (" + current.getIndex() + ")");
            }
            if (!current.getPreviousHash().equals(previous.getStoredHash())) {
                return VerificationResult.invalid(
                        i, i,
                        "block " + i + " previous_hash does not match block " + (i - 1) + "'s hash");
            }
            if (!current.calculateHash().equals(current.getStoredHash())) {
                return VerificationResult.invalid(
                        i, i, "block " + i + " hash does not match its contents (possible tampering)");
            }
        }

        return VerificationResult.valid(n);
    }

    private Block parseBlock(JsonNode node, int position) throws MalformedBlockException {
        if (node == null || !node.isObject()) {
            throw new MalformedBlockException("Entry at position " + position + " is not a JSON object");
        }

        List<String> missing = new ArrayList<>();
        for (String field : REQUIRED_FIELDS) {
            if (!node.has(field)) {
                missing.add(field);
            }
        }
        if (!missing.isEmpty()) {
            throw new MalformedBlockException(
                    "Entry at position " + position + " is missing required field(s): "
                            + String.join(", ", missing));
        }

        JsonNode indexNode = node.get("index");
        JsonNode timestampNode = node.get("timestamp");
        JsonNode dataNode = node.get("data");
        JsonNode previousHashNode = node.get("previous_hash");
        JsonNode hashNode = node.get("hash");

        if (!indexNode.isIntegralNumber()) {
            throw new MalformedBlockException("Entry at position " + position + " has a non-integer index");
        }
        if (!(timestampNode.isIntegralNumber() || timestampNode.isFloatingPointNumber())) {
            throw new MalformedBlockException("Entry at position " + position + " has a non-numeric timestamp");
        }
        if (!previousHashNode.isTextual() || previousHashNode.textValue().isEmpty()) {
            throw new MalformedBlockException("Entry at position " + position + " has an invalid previous_hash");
        }
        if (!hashNode.isTextual() || hashNode.textValue().length() != 64) {
            throw new MalformedBlockException(
                    "Entry at position " + position + " has a missing or malformed hash");
        }

        return new Block(
                indexNode.longValue(),
                timestampNode.doubleValue(),
                dataNode,
                previousHashNode.textValue(),
                hashNode.textValue()
        );
    }
}
