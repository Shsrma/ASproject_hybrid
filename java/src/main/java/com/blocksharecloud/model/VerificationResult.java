package com.blocksharecloud.model;

/**
 * Structured outcome of a blockchain/block verification, independent of how
 * it is later serialized for the HTTP response.
 */
public final class VerificationResult {

    private final boolean valid;
    private final int blocksChecked;
    private final Integer firstInvalidIndex;
    private final String reason;

    private VerificationResult(boolean valid, int blocksChecked, Integer firstInvalidIndex, String reason) {
        this.valid = valid;
        this.blocksChecked = blocksChecked;
        this.firstInvalidIndex = firstInvalidIndex;
        this.reason = reason;
    }

    public static VerificationResult valid(int blocksChecked) {
        return new VerificationResult(true, blocksChecked, null, null);
    }

    public static VerificationResult invalid(int blocksChecked, Integer firstInvalidIndex, String reason) {
        return new VerificationResult(false, blocksChecked, firstInvalidIndex, reason);
    }

    public boolean isValid() {
        return valid;
    }

    public int getBlocksChecked() {
        return blocksChecked;
    }

    public Integer getFirstInvalidIndex() {
        return firstInvalidIndex;
    }

    public String getReason() {
        return reason;
    }
}
