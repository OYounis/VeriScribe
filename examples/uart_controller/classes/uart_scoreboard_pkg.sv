/// @file uart_scoreboard_pkg.sv
/// @brief Self-checking scoreboard for the UART controller verification
/// @author VeriScribe Example
/// @version 1.0.0
/// @since 1.0.0

/// @brief Package containing the parameterisable UART scoreboard class
///
/// Import this package (and ``uart_transaction_pkg``) in testbenches
/// to access ``UartScoreboard`` and ``UartDataScoreboard``.
package uart_scoreboard_pkg;
    import uart_transaction_pkg::*;

/// @brief Parameterisable scoreboard that matches TX and RX UART transactions
///
/// The scoreboard sits between the TX driver and the RX monitor.  When the
/// driver sends a byte it calls `write_expected()`; when the monitor
/// observes a received byte it calls `write_actual()`.  The scoreboard
/// compares them in order and accumulates pass/fail statistics.
///
/// Type parameter `T` allows the scoreboard to be reused with any
/// transaction type that extends `UartTransactionBase`.
///
/// ## Usage
///
/// ```systemverilog
/// UartScoreboard #(UartTransaction) sb = new("UART_SB");
/// sb.write_expected(tx_txn);   // called by driver
/// sb.write_actual(rx_txn);     // called by monitor
/// sb.report();                 // print summary at end of sim
/// ```
///
/// @mermaid
/// sequenceDiagram
///     participant Driver
///     participant Scoreboard
///     participant Monitor
///     Driver->>Scoreboard: write_expected(tx_txn)
///     Monitor->>Scoreboard: write_actual(rx_txn)
///     Scoreboard->>Scoreboard: compare()
///     Scoreboard->>Scoreboard: update pass/fail counters
/// @endmermaid
class UartScoreboard #(type T = UartTransactionBase);

    // -----------------------------------------------------------------------
    // Fields
    // -----------------------------------------------------------------------

    /// @brief Human-readable name for log messages
    string name;

    /// @brief Expected-transaction queue (FIFO order)
    T expected_q[$];

    /// @brief Actual-transaction queue (FIFO order, drained against expected)
    T actual_q[$];

    /// @brief Number of passing comparisons
    int unsigned pass_count;

    /// @brief Number of failing comparisons
    int unsigned fail_count;

    /// @brief Number of unmatched expected transactions at report time
    int unsigned pending_count;

    /// @brief Enable verbose per-transaction logging
    bit verbose;

    // -----------------------------------------------------------------------
    // Constructor
    // -----------------------------------------------------------------------

    /// @brief Construct the scoreboard
    /// @param[in] name     Identifier used in log messages
    /// @param[in] verbose  Enable per-transaction log output (default 0)
    function new(string name = "UartScoreboard", bit verbose = 0);
        this.name        = name;
        this.verbose     = verbose;
        this.pass_count  = 0;
        this.fail_count  = 0;
        this.pending_count = 0;
    endfunction

    // -----------------------------------------------------------------------
    // Public API
    // -----------------------------------------------------------------------

    /// @brief Push one expected transaction from the TX side
    /// @param[in] txn  Transaction produced by the TX driver
    function void write_expected(T txn);
        expected_q.push_back(txn);
        if (verbose)
            $display("[%0t] %s EXPECTED: %s", $time, name, txn.to_string());
        _try_compare();
    endfunction

    /// @brief Push one observed transaction from the RX monitor
    /// @param[in] txn  Transaction captured by the RX monitor
    function void write_actual(T txn);
        actual_q.push_back(txn);
        if (verbose)
            $display("[%0t] %s ACTUAL:   %s", $time, name, txn.to_string());
        _try_compare();
    endfunction

    /// @brief Flush all pending comparisons and print a summary
    ///
    /// Call this at the end of simulation (e.g. in a `final` block or after
    /// `run_phase` completes).  Returns 1 if all transactions matched,
    /// 0 if there were any failures or pending items.
    ///
    /// @return 1 = all pass, 0 = one or more failures/pending
    function bit report();
        pending_count = expected_q.size();
        $display("");
        $display("======================================");
        $display("  Scoreboard: %s", name);
        $display("  PASS:    %0d", pass_count);
        $display("  FAIL:    %0d", fail_count);
        $display("  PENDING: %0d (unmatched expected)", pending_count);
        $display("======================================");
        return (fail_count == 0) && (pending_count == 0);
    endfunction

    // -----------------------------------------------------------------------
    // Private helpers
    // -----------------------------------------------------------------------

    /// @brief Internal — drain both queues in order and compare
    local function void _try_compare();
        while (expected_q.size() > 0 && actual_q.size() > 0) begin
            T exp_txn = expected_q.pop_front();
            T act_txn = actual_q.pop_front();
            if (exp_txn.compare(act_txn)) begin
                pass_count++;
                if (verbose)
                    $display("[%0t] %s PASS txn_id=%0d", $time, name, exp_txn.txn_id);
            end else begin
                fail_count++;
                $error("[%0t] %s FAIL\n  EXP: %s\n  ACT: %s",
                       $time, name, exp_txn.to_string(), act_txn.to_string());
            end
        end
    endfunction

endclass

/// @brief Specialisation of UartScoreboard for UartTransaction objects
///
/// This convenience typedef makes test code less verbose.
typedef UartScoreboard #(UartTransaction) UartDataScoreboard;

endpackage
