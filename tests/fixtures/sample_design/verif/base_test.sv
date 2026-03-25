/// @file base_test.sv
/// @brief Verification base classes for bus transactions
/// @author Verification Team

/// @brief Base transaction for bus operations
/// @see pkg_common::txn_type_e
class base_transaction;
    /// @brief Transaction address
    rand logic [31:0] addr;
    /// @brief Transaction data
    rand logic [63:0] data;
    /// @brief Transaction type
    rand pkg_common::txn_type_e txn_type;

    /// @brief Address must be word-aligned
    constraint c_addr_aligned {
        addr[1:0] == 2'b00;
    }

    /// @brief Data must be non-zero for writes
    constraint c_write_data {
        (txn_type == pkg_common::TXN_WRITE) -> (data != '0);
    }

    /// @brief Convert transaction to string for debug
    /// @return Formatted string representation
    virtual function string convert2string();
        return $sformatf("addr=0x%08h data=0x%016h type=%s",
                         addr, data, txn_type.name());
    endfunction

    /// @brief Compare two transactions
    /// @param[in] other Transaction to compare against
    /// @return 1 if equal, 0 otherwise
    virtual function bit compare(base_transaction other);
        return (addr == other.addr) &&
               (data == other.data) &&
               (txn_type == other.txn_type);
    endfunction
endclass

/// @brief Read transaction extends base
/// @deprecated Use burst_transaction instead for new designs
class read_transaction extends base_transaction;
    /// @brief Burst length for read operations
    rand int burst_length;

    /// @brief Burst length range constraint
    constraint c_burst {
        burst_length inside {[1:16]};
    }

    /// @brief Type is always read
    constraint c_type_read {
        txn_type == pkg_common::TXN_READ;
    }
endclass

/// @brief Write transaction with byte enables
class write_transaction extends base_transaction;
    /// @brief Byte enable mask
    rand logic [7:0] byte_en;

    /// @brief At least one byte must be enabled
    constraint c_byte_en {
        byte_en != 8'h00;
    }

    /// @brief Type is always write
    constraint c_type_write {
        txn_type == pkg_common::TXN_WRITE;
    }
endclass

/// @brief Bus scoreboard with functional coverage
class bus_scoreboard;
    /// @brief Expected transaction queue
    base_transaction expected_queue[$];
    /// @brief Match count
    int match_count;
    /// @brief Mismatch count
    int mismatch_count;

    /// @brief Transaction type coverage
    covergroup cg_txn_type with function sample(pkg_common::txn_type_e t);
        cp_type: coverpoint t {
            bins reads  = {pkg_common::TXN_READ};
            bins writes = {pkg_common::TXN_WRITE};
            bins bursts = {pkg_common::TXN_BURST};
            bins atomic = {pkg_common::TXN_ATOMIC};
            bins fence  = {pkg_common::TXN_FENCE};
        }
    endgroup

    /// @brief Construct scoreboard instance
    function new();
        cg_txn_type = new();
        match_count = 0;
        mismatch_count = 0;
    endfunction

    /// @brief Add expected transaction
    /// @param[in] txn Transaction to expect
    function void add_expected(base_transaction txn);
        expected_queue.push_back(txn);
    endfunction

    /// @brief Check received transaction against expected
    /// @param[in] txn Received transaction
    /// @return 1 if match found, 0 otherwise
    function bit check(base_transaction txn);
        cg_txn_type.sample(txn.txn_type);
        foreach (expected_queue[i]) begin
            if (txn.compare(expected_queue[i])) begin
                expected_queue.delete(i);
                match_count++;
                return 1;
            end
        end
        mismatch_count++;
        return 0;
    endfunction

    /// @brief Report final scoreboard status
    function void report();
        $display("Scoreboard: %0d matches, %0d mismatches, %0d pending",
                 match_count, mismatch_count, expected_queue.size());
    endfunction
endclass
