/// @file uart_tx.sv
/// @brief UART transmitter with FIFO and 16× oversampling clock
/// @author VeriScribe Example
/// @version 1.0.0
/// @since 1.0.0

/// @brief UART transmitter — serialises bytes from an internal FIFO
///
/// The transmitter accepts bytes via a simple push interface.  Internally it
/// buffers up to `FIFO_DEPTH` bytes (see `uart_pkg`), generates a 16×
/// oversampling clock tick from `baud_div`, and serialises each frame as:
///   START | D0..D7 | [PARITY] | STOP(×1 or ×2)
///
/// @param DATA_W   Width of the data bus (default 8 — do not change for UART)
///
/// @wavedrom
/// {
///   "signal": [
///     {"name": "clk",      "wave": "p............"},
///     {"name": "tx_push",  "wave": "010.........."},
///     {"name": "tx_data",  "wave": "x=x..........", "data": ["0x41"]},
///     {"name": "tx_full",  "wave": "0............"},
///     {},
///     {"name": "txd",      "wave": "1.0.=.=.=.=.1", "data": ["0","1","0","0"]},
///     {"name": "tx_busy",  "wave": "0.1.........0"}
///   ],
///   "head": {"text": "UART TX: transmit byte 0x41 ('A')"}
/// }
module uart_tx
    import uart_pkg::*;
#(
    parameter int DATA_W = 8
)(
    /// @port clk    System clock
    input  logic                 clk,
    /// @port rst_n  Active-low synchronous reset
    input  logic                 rst_n,
    /// @port cfg    UART configuration (baud_div, parity, stop_bits, tx_en)
    input  uart_cfg_t            cfg,
    /// @port tx_push   Strobe: push one byte into the TX FIFO
    input  logic                 tx_push,
    /// @port tx_data   Byte to transmit
    input  logic [DATA_W-1:0]    tx_data,
    /// @port tx_full   TX FIFO is full — do not push when asserted
    output logic                 tx_full,
    /// @port tx_empty  TX FIFO is empty
    output logic                 tx_empty,
    /// @port txd       Serial output line (idle-high)
    output logic                 txd,
    /// @port tx_busy   Asserted while a frame is being serialised
    output logic                 tx_busy
);

    // -----------------------------------------------------------------------
    // Local types
    // -----------------------------------------------------------------------

    /// @brief Transmitter FSM states
    typedef enum logic [2:0] {
        TX_IDLE,   //!< Waiting for data
        TX_START,  //!< Sending start bit
        TX_DATA,   //!< Shifting data bits
        TX_PARITY, //!< Sending parity bit (when enabled)
        TX_STOP    //!< Sending stop bit(s)
    } tx_state_e;

    // -----------------------------------------------------------------------
    // Internal signals
    // -----------------------------------------------------------------------

    /// @brief Current FSM state
    tx_state_e state, next_state;

    /// @brief 16× oversampling baud tick
    logic baud_tick;

    /// @brief Baud-rate prescaler counter
    logic [uart_pkg::BAUD_DIV_WIDTH-1:0] baud_cnt;

    /// @brief Oversample counter (0-15)
    logic [3:0] os_cnt;

    /// @brief Shift register holding the current frame
    logic [DATA_W-1:0] shift_reg;

    /// @brief Bit index within the frame
    logic [3:0] bit_cnt;

    /// @brief Stop-bit counter
    logic stop_cnt;

    /// @brief Parity accumulator
    logic parity_bit;

    // -----------------------------------------------------------------------
    // Simple synchronous FIFO (power-of-2 depth via pointer wrap)
    // -----------------------------------------------------------------------

    /// @brief FIFO storage array
    logic [DATA_W-1:0] fifo_mem [uart_pkg::FIFO_DEPTH];

    /// @brief FIFO write pointer
    logic [$clog2(uart_pkg::FIFO_DEPTH):0] wr_ptr;

    /// @brief FIFO read pointer
    logic [$clog2(uart_pkg::FIFO_DEPTH):0] rd_ptr;

    /// @brief Number of entries currently in the FIFO
    logic [$clog2(uart_pkg::FIFO_DEPTH):0] fifo_count;

    assign fifo_count = wr_ptr - rd_ptr;
    assign tx_full    = (fifo_count == uart_pkg::FIFO_DEPTH);
    assign tx_empty   = (fifo_count == 0);

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            wr_ptr <= '0;
        end else if (tx_push && !tx_full && cfg.tx_en) begin
            fifo_mem[wr_ptr[$clog2(uart_pkg::FIFO_DEPTH)-1:0]] <= tx_data;
            wr_ptr <= wr_ptr + 1'b1;
        end
    end

    // -----------------------------------------------------------------------
    // Baud-rate generator (16× oversampling)
    // -----------------------------------------------------------------------

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            baud_cnt  <= '0;
            baud_tick <= 1'b0;
        end else if (baud_cnt == cfg.baud_div - 1) begin
            baud_cnt  <= '0;
            baud_tick <= 1'b1;
        end else begin
            baud_cnt  <= baud_cnt + 1'b1;
            baud_tick <= 1'b0;
        end
    end

    // -----------------------------------------------------------------------
    // Oversample counter and bit-centre detection
    // -----------------------------------------------------------------------

    always_ff @(posedge clk) begin
        if (!rst_n)
            os_cnt <= '0;
        else if (baud_tick)
            os_cnt <= (state == TX_IDLE) ? '0 : os_cnt + 1'b1;
    end

    // -----------------------------------------------------------------------
    // TX FSM
    // -----------------------------------------------------------------------

    assign tx_busy = (state != TX_IDLE);

    always_ff @(posedge clk) begin
        if (!rst_n)
            state <= TX_IDLE;
        else
            state <= next_state;
    end

    always_comb begin
        next_state = state;
        case (state)
            TX_IDLE:  if (!tx_empty && cfg.tx_en)  next_state = TX_START;
            TX_START: if (baud_tick && os_cnt == 15) next_state = TX_DATA;
            TX_DATA:  if (baud_tick && os_cnt == 15 && bit_cnt == DATA_W - 1)
                          next_state = (cfg.parity != uart_pkg::PARITY_NONE) ? TX_PARITY : TX_STOP;
            TX_PARITY:if (baud_tick && os_cnt == 15) next_state = TX_STOP;
            TX_STOP: begin
                logic stop_done;
                stop_done = (cfg.stop_bits == uart_pkg::STOP_2) ? stop_cnt == 1 : stop_cnt == 0;
                if (baud_tick && os_cnt == 15 && stop_done)
                    next_state = TX_IDLE;
            end
            default:  next_state = TX_IDLE;
        endcase
    end

    // -----------------------------------------------------------------------
    // Serial output and shift register
    // -----------------------------------------------------------------------

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            txd        <= 1'b1;
            shift_reg  <= '0;
            bit_cnt    <= '0;
            stop_cnt   <= '0;
            parity_bit <= '0;
            rd_ptr     <= '0;
        end else begin
            case (state)
                TX_IDLE: begin
                    txd <= 1'b1;
                    if (!tx_empty && cfg.tx_en) begin
                        shift_reg  <= fifo_mem[rd_ptr[$clog2(uart_pkg::FIFO_DEPTH)-1:0]];
                        parity_bit <=
                            (cfg.parity == uart_pkg::PARITY_ODD)
                            ? odd_parity8(fifo_mem[rd_ptr[$clog2(uart_pkg::FIFO_DEPTH)-1:0]])
                            : ^fifo_mem[rd_ptr[$clog2(uart_pkg::FIFO_DEPTH)-1:0]];
                        rd_ptr     <= rd_ptr + 1'b1;
                    end
                end
                TX_START: txd <= 1'b0;
                TX_DATA: if (baud_tick && os_cnt == 15) begin
                    txd       <= shift_reg[0];
                    shift_reg <= {1'b0, shift_reg[DATA_W-1:1]};
                    bit_cnt   <= bit_cnt + 1'b1;
                end
                TX_PARITY: txd <= parity_bit;
                TX_STOP: begin
                    txd <= 1'b1;
                    if (baud_tick && os_cnt == 15)
                        stop_cnt <= stop_cnt + 1'b1;
                    if (next_state == TX_IDLE)
                        stop_cnt <= '0;
                end
                default: txd <= 1'b1;
            endcase
        end
    end

endmodule
