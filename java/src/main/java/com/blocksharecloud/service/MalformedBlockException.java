package com.blocksharecloud.service;

/**
 * Raised when a block entry in a verification request is missing a
 * required field or has a field of the wrong type/shape - mirrors the
 * conditions {@code Blockchain._block_from_dict} rejects in
 * {@code python/blocksharecloud/core/blockchain.py}.
 */
public class MalformedBlockException extends Exception {

    public MalformedBlockException(String message) {
        super(message);
    }
}
