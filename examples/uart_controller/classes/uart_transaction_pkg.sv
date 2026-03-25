/// @file uart_transaction.sv
/// @brief UART transaction object and sequence-item base class
/// @author VeriScribe Example
/// @version 1.0.0
/// @since 1.0.0

/// @brief Package containing the UART transaction sequence-item classes
///
/// Import this package in testbenches and scoreboards to access
/// ``UartTransactionBase`` and ``UartTransaction``.
package uart_transaction_pkg;
    import uart_pkg::*;

/// @brief Abstract base class for all UART sequence items
///
/// Provides a common interface for serialisation, comparison, and display
/// that all concrete transaction types must implement.  Inheriting from this
/// virtual class ensures that scoreboards and monitors remain polymorphic.
virtual class UartTransactionBase;

    /// @brief Unique monotonically-increasing transaction ID
    int unsigned txn_id;

    /// @brief Simulation timestamp (ns) when the transaction was created
    realtime created_at;

    /// @brief Protected constructor — only subclasses may instantiate
    function new();
        static int unsigned id_gen = 0;
        txn_id     = id_gen++;
        created_at = $realtime;
    endfunction

    /// @brief Serialise this transaction to a human-readable string
    /// @return Formatted string representation
    pure virtual function string to_string();

    /// @brief Deep-compare this transaction with another of the same type
    /// @param[in] other  Transaction to compare against
    /// @return 1 if equal, 0 otherwise
    pure virtual function bit compare(UartTransactionBase other);

    /// @brief Clone this transaction (deep copy)
    /// @return A new transaction object with identical field values
    pure virtual function UartTransactionBase clone();

endclass

/// @brief Concrete UART data transaction — one transferred byte
///
/// Captures a single UART byte along with the framing parameters that were
/// active when it was sent or received.  Used by both the driver and the
/// monitor to exchange data with the scoreboard.
///
/// Example usage:
/// ```systemverilog
/// UartTransaction txn = new(.data(8'h41), .parity(uart_pkg::PARITY_ODD));
/// $display("%s", txn.to_string());
/// ```
class UartTransaction extends UartTransactionBase;

    // -----------------------------------------------------------------------
    // Fields
    // -----------------------------------------------------------------------

    /// @brief Data byte being transferred
    logic [7:0] data;

    /// @brief Parity mode used when this transaction was framed
    parity_mode_e parity;

    /// @brief Stop-bit count used when this transaction was framed
    stop_bits_e stop_bits;

    /// @brief Computed parity bit (1 = mark, 0 = space)
    logic parity_bit;

    /// @brief Error flags reported by the receiver (ERR_NONE on TX side)
    uart_error_e rx_error;

    /// @brief Direction: 1 = TX (outgoing), 0 = RX (incoming)
    bit is_tx;

    // -----------------------------------------------------------------------
    // Constructor
    // -----------------------------------------------------------------------

    /// @brief Create a new UART transaction
    /// @param[in] data       Data byte (default 0x00)
    /// @param[in] parity     Parity mode (default PARITY_NONE)
    /// @param[in] stop_bits  Stop bit count (default STOP_1)
    /// @param[in] is_tx      Direction flag (default 1 = TX)
    function new(
        logic [7:0]   data      = 8'h00,
        parity_mode_e parity    = PARITY_NONE,
        stop_bits_e   stop_bits = STOP_1,
        bit           is_tx     = 1
    );
        super.new();
        this.data      = data;
        this.parity    = parity;
        this.stop_bits = stop_bits;
        this.is_tx     = is_tx;
        this.rx_error  = ERR_NONE;
        _compute_parity();
    endfunction

    // -----------------------------------------------------------------------
    // Methods
    // -----------------------------------------------------------------------

    /// @brief Compute and store the parity bit based on data and parity mode
    function void _compute_parity();
        case (parity)
            PARITY_ODD:  parity_bit = odd_parity8(data);
            PARITY_EVEN: parity_bit = ^data;
            PARITY_MARK: parity_bit = 1'b1;
            default:     parity_bit = 1'b0;
        endcase
    endfunction

    /// @brief Return true if the receiver reported any error for this byte
    function bit has_error();
        return (rx_error != ERR_NONE);
    endfunction

    // -----------------------------------------------------------------------
    // Virtual overrides
    // -----------------------------------------------------------------------

    /// @brief Serialise this transaction to a readable string
    virtual function string to_string();
        return $sformatf(
            "[%0d] %s data=0x%02h parity=%s stop=%s err=%s @%0t",
            txn_id,
            is_tx ? "TX" : "RX",
            data,
            parity.name(),
            stop_bits.name(),
            rx_error.name(),
            created_at
        );
    endfunction

    /// @brief Deep-compare two UART transactions
    ///
    /// Only data and framing are compared; direction and timestamps are ignored.
    ///
    /// @param[in] other  Object to compare against (must be a UartTransaction)
    /// @return 1 if all payload fields match, 0 otherwise
    virtual function bit compare(UartTransactionBase other);
        UartTransaction o;
        if (!$cast(o, other)) return 0;
        return (data      == o.data)      &&
               (parity    == o.parity)    &&
               (stop_bits == o.stop_bits) &&
               (rx_error  == o.rx_error);
    endfunction

    /// @brief Deep-copy this transaction
    virtual function UartTransactionBase clone();
        UartTransaction c = new(data, parity, stop_bits, is_tx);
        c.rx_error = this.rx_error;
        return c;
    endfunction

endclass

endpackage
