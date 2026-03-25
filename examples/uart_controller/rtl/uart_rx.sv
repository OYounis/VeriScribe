/// @file uart_rx.sv
/// @brief UART receiver with 16× oversampling and optional parity check
/// @author VeriScribe Example
/// @version 1.0.0
/// @since 1.0.0

/// @brief UART receiver — deserialises an incoming bit-stream into bytes
///
/// Uses 16× oversampling and samples each bit at the mid-point (sample 8)
/// to maximise noise margin.  Detected bytes are pushed into an internal
/// FIFO.  If the FIFO is full when a new byte arrives, an overrun error is
/// flagged in `rx_error`.
///
/// @param DATA_W   Width of the data bus (default 8)
///
/// @wavedrom
/// {
///   "signal": [
///     {"name": "clk",      "wave": "p..............."},
///     {"name": "rxd",      "wave": "1.0.=.=.=.=.=.1.", "data": ["0","1","0","0","0","0"]},
///     {},
///     {"name": "rx_valid", "wave": "0..............10"},
///     {"name": "rx_data",  "wave": "x..............=x", "data": ["0x41"]},
///     {"name": "rx_error", "wave": "0................"}
///   ],
///   "head": {"text": "UART RX: receive byte 0x41 ('A')"}
/// }
module uart_rx
    import uart_pkg::*;
#(
    parameter int DATA_W = 8
)(
    /// @port clk       System clock
    input  logic                clk,
    /// @port rst_n     Active-low synchronous reset
    input  logic                rst_n,
    /// @port cfg       UART configuration (baud_div, parity, rx_en)
    input  uart_cfg_t           cfg,
    /// @port rxd       Serial input line
    input  logic                rxd,
    /// @port rx_pop    Strobe: pop one byte from the RX FIFO
    input  logic                rx_pop,
    /// @port rx_data   Received byte (valid when rx_valid is high)
    output logic [DATA_W-1:0]   rx_data,
    /// @port rx_valid  RX FIFO has at least one byte available
    output logic                rx_valid,
    /// @port rx_full   RX FIFO is full — incoming bytes will be lost
    output logic                rx_full,
    /// @port rx_busy   Receiver is actively sampling a frame
    output logic                rx_busy,
    /// @port rx_error  Error flags for the most recently received byte
    output uart_error_e         rx_error
);

    // -----------------------------------------------------------------------
    // Local types
    // -----------------------------------------------------------------------

    /// @brief Receiver FSM states
    typedef enum logic [2:0] {
        RX_IDLE,   //!< Waiting for start bit
        RX_START,  //!< Validating start bit (mid-point check)
        RX_DATA,   //!< Sampling data bits
        RX_PARITY, //!< Checking parity bit
        RX_STOP    //!< Checking stop bit(s)
    } rx_state_e;

    // -----------------------------------------------------------------------
    // Input synchroniser (2-FF metastability guard)
    // -----------------------------------------------------------------------

    /// @brief First synchroniser stage
    logic rxd_sync1;

    /// @brief Second synchroniser stage (use this throughout)
    logic rxd_sync;

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            rxd_sync1 <= 1'b1;
            rxd_sync  <= 1'b1;
        end else begin
            rxd_sync1 <= rxd;
            rxd_sync  <= rxd_sync1;
        end
    end

    // -----------------------------------------------------------------------
    // Baud-rate generator (16× oversampling)
    // -----------------------------------------------------------------------

    /// @brief Baud-rate prescaler counter
    logic [uart_pkg::BAUD_DIV_WIDTH-1:0] baud_cnt;

    /// @brief 16× oversampling tick
    logic baud_tick;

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
    // RX FSM state (declared early — used in os_cnt reset logic below)
    // -----------------------------------------------------------------------

    rx_state_e state, next_state;

    // -----------------------------------------------------------------------
    // Oversample counter
    // -----------------------------------------------------------------------

    /// @brief Oversample counter within a bit period (0-15)
    logic [3:0] os_cnt;

    always_ff @(posedge clk) begin
        if (!rst_n)
            os_cnt <= '0;
        else if (baud_tick)
            os_cnt <= (state == RX_IDLE) ? '0 : os_cnt + 1'b1;
    end

    // -----------------------------------------------------------------------
    // RX FIFO
    // -----------------------------------------------------------------------

    /// @brief FIFO storage
    logic [DATA_W-1:0] fifo_mem [uart_pkg::FIFO_DEPTH];

    /// @brief FIFO write pointer
    logic [$clog2(uart_pkg::FIFO_DEPTH):0] wr_ptr;

    /// @brief FIFO read pointer
    logic [$clog2(uart_pkg::FIFO_DEPTH):0] rd_ptr;

    logic [$clog2(uart_pkg::FIFO_DEPTH):0] fifo_count;
    assign fifo_count = wr_ptr - rd_ptr;
    assign rx_full    = (fifo_count == uart_pkg::FIFO_DEPTH);
    assign rx_valid   = (fifo_count != 0);
    assign rx_data    = fifo_mem[rd_ptr[$clog2(uart_pkg::FIFO_DEPTH)-1:0]];

    always_ff @(posedge clk) begin
        if (!rst_n)
            rd_ptr <= '0;
        else if (rx_pop && rx_valid)
            rd_ptr <= rd_ptr + 1'b1;
    end

    // -----------------------------------------------------------------------
    // RX FSM
    // -----------------------------------------------------------------------

    assign rx_busy = (state != RX_IDLE);

    // -----------------------------------------------------------------------
    // Shift register, error detection, and FIFO write
    // (declared here — bit_cnt is referenced in the FSM always_comb below)
    // -----------------------------------------------------------------------

    /// @brief Received data shift register
    logic [DATA_W-1:0] shift_reg;

    /// @brief Bit counter within the current frame
    logic [3:0] bit_cnt;

    always_ff @(posedge clk) begin
        if (!rst_n)
            state <= RX_IDLE;
        else
            state <= next_state;
    end

    always_comb begin
        next_state = state;
        case (state)
            RX_IDLE:   if (!rxd_sync && cfg.rx_en)           next_state = RX_START;
            RX_START:  if (baud_tick && os_cnt == 7)
                           next_state = rxd_sync ? RX_IDLE : RX_DATA;
            RX_DATA:   if (baud_tick && os_cnt == 15 && bit_cnt == DATA_W - 1)
                           next_state = (cfg.parity != uart_pkg::PARITY_NONE)
                                        ? RX_PARITY : RX_STOP;
            RX_PARITY: if (baud_tick && os_cnt == 15) next_state = RX_STOP;
            RX_STOP:   if (baud_tick && os_cnt == 15) next_state = RX_IDLE;
            default:   next_state = RX_IDLE;
        endcase
    end

    /// @brief Parity accumulator
    logic parity_acc;

    /// @brief Expected parity bit derived combinationally from cfg and accumulator
    logic expected_parity;

    always_comb begin
        case (cfg.parity)
            uart_pkg::PARITY_ODD:  expected_parity = ~parity_acc;
            uart_pkg::PARITY_EVEN: expected_parity = parity_acc;
            uart_pkg::PARITY_MARK: expected_parity = 1'b1;
            default:               expected_parity = 1'b0;
        endcase
    end

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            shift_reg <= '0;
            bit_cnt   <= '0;
            parity_acc<= '0;
            rx_error  <= ERR_NONE;
            wr_ptr    <= '0;
        end else begin
            case (state)
                RX_IDLE: begin
                    bit_cnt    <= '0;
                    parity_acc <= '0;
                    rx_error   <= ERR_NONE;
                end

                RX_DATA: if (baud_tick && os_cnt == 8) begin
                    shift_reg  <= {rxd_sync, shift_reg[DATA_W-1:1]};
                    parity_acc <= parity_acc ^ rxd_sync;
                    bit_cnt    <= bit_cnt + 1'b1;
                end

                RX_PARITY: if (baud_tick && os_cnt == 8) begin
                    if (rxd_sync != expected_parity)
                        rx_error <= ERR_PARITY;
                end

                RX_STOP: if (baud_tick && os_cnt == 8) begin
                    if (!rxd_sync) begin
                        rx_error <= ERR_FRAMING;
                    end else if (rx_full) begin
                        rx_error <= ERR_OVERRUN;
                    end else begin
                        fifo_mem[wr_ptr[$clog2(uart_pkg::FIFO_DEPTH)-1:0]] <= shift_reg;
                        wr_ptr <= wr_ptr + 1'b1;
                    end
                end

                default: ;
            endcase
        end
    end

endmodule
