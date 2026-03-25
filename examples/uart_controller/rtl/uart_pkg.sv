/// @file uart_pkg.sv
/// @brief UART controller shared types, parameters, and utilities
/// @author VeriScribe Example
/// @version 1.0.0
/// @since 1.0.0

/// @brief Package containing all shared definitions for the UART controller
///
/// This package centralises baud-rate constants, parity and stop-bit enums,
/// packed structs for the TX/RX configuration registers, and helper functions
/// used throughout the UART subsystem.
package uart_pkg;

    // -----------------------------------------------------------------------
    // Parameters
    // -----------------------------------------------------------------------

    /// @brief Default system clock frequency in Hz (50 MHz)
    parameter int CLK_FREQ_HZ = 50000000;

    /// @brief Default baud rate (115200 baud)
    parameter int DEFAULT_BAUD = 115200;

    /// @brief FIFO depth for both TX and RX FIFOs (must be a power of 2)
    parameter int FIFO_DEPTH = 16;

    /// @brief Width of the baud-rate divisor register
    parameter int BAUD_DIV_WIDTH = 16;

    // -----------------------------------------------------------------------
    // Enumerations
    // -----------------------------------------------------------------------

    /// @brief Parity mode selection
    typedef enum logic [1:0] {
        PARITY_NONE  = 2'b00, //!< No parity bit
        PARITY_ODD   = 2'b01, //!< Odd parity
        PARITY_EVEN  = 2'b10, //!< Even parity
        PARITY_MARK  = 2'b11  //!< Mark parity (parity bit always 1)
    } parity_mode_e;

    /// @brief Number of stop bits
    typedef enum logic {
        STOP_1 = 1'b0, //!< 1 stop bit
        STOP_2 = 1'b1  //!< 2 stop bits
    } stop_bits_e;

    /// @brief UART frame error flags
    typedef enum logic [2:0] {
        ERR_NONE     = 3'b000, //!< No error
        ERR_FRAMING  = 3'b001, //!< Stop bit not detected
        ERR_PARITY   = 3'b010, //!< Parity mismatch
        ERR_OVERRUN  = 3'b100  //!< RX FIFO overrun
    } uart_error_e;

    // -----------------------------------------------------------------------
    // Structs
    // -----------------------------------------------------------------------

    /// @brief UART configuration register (packed, register-file friendly)
    ///
    /// Written once by software before enabling the UART.  All fields take
    /// effect on the next transaction after the UART is (re-)enabled.
    typedef struct packed {
        logic [BAUD_DIV_WIDTH-1:0] baud_div;   //!< Clock divisor: CLK_FREQ / (BAUD * 16)
        parity_mode_e              parity;      //!< Parity mode
        stop_bits_e                stop_bits;   //!< Stop bit count
        logic                      loopback;    //!< Enable internal loopback
        logic                      tx_en;       //!< Enable transmitter
        logic                      rx_en;       //!< Enable receiver
    } uart_cfg_t;

    /// @brief UART status register (read-only from software)
    typedef struct packed {
        logic tx_empty;  //!< TX FIFO is empty
        logic tx_full;   //!< TX FIFO is full
        logic rx_empty;  //!< RX FIFO is empty
        logic rx_full;   //!< RX FIFO is full
        logic tx_busy;   //!< Transmitter is actively sending
        logic rx_busy;   //!< Receiver is actively sampling
    } uart_status_t;

    // -----------------------------------------------------------------------
    // Functions
    // -----------------------------------------------------------------------

    /// @brief Compute the baud-rate clock divisor
    ///
    /// The 16× oversampling clock tick is derived as:
    ///   divisor = CLK_FREQ_HZ / (baud_rate × 16)
    ///
    /// @param[in] clk_hz   System clock frequency in Hz
    /// @param[in] baud     Desired baud rate
    /// @return 16-bit divisor value (saturates at 2^BAUD_DIV_WIDTH - 1)
    function automatic logic [BAUD_DIV_WIDTH-1:0] calc_baud_div(
        input int clk_hz,
        input int baud
    );
        int div = clk_hz / (baud * 16);
        if (div > (2**BAUD_DIV_WIDTH - 1))
            return '1;
        return BAUD_DIV_WIDTH'(div);
    endfunction

    /// @brief Compute odd parity over 8 data bits
    /// @param[in] data 8-bit data word
    /// @return 1 if the number of set bits is even (odd-parity complement)
    function automatic logic odd_parity8(input logic [7:0] data);
        return ~(^data);
    endfunction

endpackage
