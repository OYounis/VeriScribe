/// @file uart_ctrl.sv
/// @brief Top-level UART controller integrating TX, RX, and APB register interface
/// @author VeriScribe Example
/// @version 1.0.0
/// @since 1.0.0

/// @brief Top-level UART controller with APB slave register interface
///
/// Integrates the UART transmitter (`uart_tx`), receiver (`uart_rx`), and a
/// minimal APB3 register file.  Software configures the UART by writing the
/// configuration and baud-divisor registers, then reads status and received
/// data through the same APB interface.
///
/// ## Register Map
///
/// | Offset | Name      | Access | Description                        |
/// |--------|-----------|--------|------------------------------------|
/// | 0x00   | CFG       | R/W    | UART configuration register        |
/// | 0x04   | STATUS    | RO     | TX/RX status flags                 |
/// | 0x08   | TX_DATA   | WO     | Write a byte to the TX FIFO        |
/// | 0x0C   | RX_DATA   | RO     | Read a byte from the RX FIFO       |
/// | 0x10   | IRQ_EN    | R/W    | Interrupt enable mask              |
/// | 0x14   | IRQ_STAT  | R/W1C  | Interrupt status (write-1-to-clear)|
///
/// @param DATA_W   UART data width (default 8, do not change)
/// @param ADDR_W   APB address bus width (default 8)
///
/// @mermaid
/// graph LR
///     APB[APB Master] -->|write CFG| REG[Register File]
///     APB -->|write TX_DATA| TX[uart_tx]
///     APB -->|read RX_DATA| RX[uart_rx]
///     REG -->|uart_cfg_t| TX
///     REG -->|uart_cfg_t| RX
///     TX -->|txd| PAD[IO Pads]
///     PAD -->|rxd| RX
///     TX -->|tx_full/empty| REG
///     RX -->|rx_valid/full/error| REG
///     REG -->|irq| CPU[CPU]
/// @endmermaid
module uart_ctrl
    import uart_pkg::*;
#(
    parameter int DATA_W = 8,
    parameter int ADDR_W = 8
)(
    // ------------------------------------------------------------------
    // Clock and reset
    // ------------------------------------------------------------------
    /// @port clk    System clock
    input  logic                 clk,
    /// @port rst_n  Active-low synchronous reset
    input  logic                 rst_n,

    // ------------------------------------------------------------------
    // APB slave interface
    // ------------------------------------------------------------------
    /// @port psel    APB peripheral select
    input  logic                 psel,
    /// @port penable APB enable phase
    input  logic                 penable,
    /// @port pwrite  APB transfer direction (1 = write)
    input  logic                 pwrite,
    /// @port paddr   APB address
    input  logic [ADDR_W-1:0]    paddr,
    /// @port pwdata  APB write data
    input  logic [31:0]          pwdata,
    /// @port prdata  APB read data
    output logic [31:0]          prdata,
    /// @port pready  APB ready (tie to 1 for zero-wait-state)
    output logic                 pready,
    /// @port pslverr APB slave error
    output logic                 pslverr,

    // ------------------------------------------------------------------
    // UART serial lines
    // ------------------------------------------------------------------
    /// @port txd  UART transmit line
    output logic                 txd,
    /// @port rxd  UART receive line
    input  logic                 rxd,

    // ------------------------------------------------------------------
    // Interrupt
    // ------------------------------------------------------------------
    /// @port irq  Level-high interrupt request to the CPU
    output logic                 irq
);

    // -----------------------------------------------------------------------
    // Register addresses
    // -----------------------------------------------------------------------

    /// @brief Offset of the CFG register
    localparam logic [ADDR_W-1:0] RegCfg     = 8'h00;

    /// @brief Offset of the STATUS register
    localparam logic [ADDR_W-1:0] RegStatus  = 8'h04;

    /// @brief Offset of the TX_DATA register
    localparam logic [ADDR_W-1:0] RegTxData  = 8'h08;

    /// @brief Offset of the RX_DATA register
    localparam logic [ADDR_W-1:0] RegRxData  = 8'h0C;

    /// @brief Offset of the IRQ_EN register
    localparam logic [ADDR_W-1:0] RegIrqEn   = 8'h10;

    /// @brief Offset of the IRQ_STAT register
    localparam logic [ADDR_W-1:0] RegIrqStat = 8'h14;

    // -----------------------------------------------------------------------
    // Internal registers and wires
    // -----------------------------------------------------------------------

    /// @brief Stored UART configuration
    uart_cfg_t cfg_reg;

    /// @brief Interrupt enable bits [tx_empty, rx_valid, rx_error]
    logic [2:0] irq_en;

    /// @brief Interrupt status bits (sticky, W1C)
    logic [2:0] irq_stat;

    /// @brief APB access decoded as a write in the enable phase
    logic apb_write;

    /// @brief APB access decoded as a read in the enable phase
    logic apb_read;

    assign apb_write = psel && penable &&  pwrite;
    assign apb_read  = psel && penable && !pwrite;
    assign pready    = 1'b1;
    assign pslverr   = 1'b0;

    // -----------------------------------------------------------------------
    // TX and RX sub-module signals
    // -----------------------------------------------------------------------

    logic                 tx_push, tx_full, tx_empty, tx_busy;
    logic [DATA_W-1:0]    tx_wdata;
    logic                 rx_pop,  rx_valid, rx_full,  rx_busy;
    logic [DATA_W-1:0]    rx_rdata;
    uart_error_e          rx_error;
    uart_status_t         status;

    assign status = '{
        tx_empty: tx_empty,
        tx_full:  tx_full,
        rx_empty: !rx_valid,
        rx_full:  rx_full,
        tx_busy:  tx_busy,
        rx_busy:  rx_busy
    };

    // -----------------------------------------------------------------------
    // TX sub-module
    // -----------------------------------------------------------------------

    /// @brief UART transmitter instance
    uart_tx #(.DATA_W(DATA_W)) u_tx (
        .clk      (clk),
        .rst_n    (rst_n),
        .cfg      (cfg_reg),
        .tx_push  (tx_push),
        .tx_data  (tx_wdata),
        .tx_full  (tx_full),
        .tx_empty (tx_empty),
        .txd      (txd),
        .tx_busy  (tx_busy)
    );

    // -----------------------------------------------------------------------
    // RX sub-module
    // -----------------------------------------------------------------------

    /// @brief UART receiver instance
    uart_rx #(.DATA_W(DATA_W)) u_rx (
        .clk      (clk),
        .rst_n    (rst_n),
        .cfg      (cfg_reg),
        .rxd      (rxd),
        .rx_pop   (rx_pop),
        .rx_data  (rx_rdata),
        .rx_valid (rx_valid),
        .rx_full  (rx_full),
        .rx_busy  (rx_busy),
        .rx_error (rx_error)
    );

    // -----------------------------------------------------------------------
    // APB write path — register file
    // -----------------------------------------------------------------------

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            cfg_reg      <= '{ baud_div: calc_baud_div(CLK_FREQ_HZ, DEFAULT_BAUD),
                                parity:   PARITY_NONE,
                                stop_bits: STOP_1,
                                loopback: 1'b0,
                                tx_en:    1'b1,
                                rx_en:    1'b1 };
            irq_en       <= '0;
            irq_stat     <= '0;
            tx_push      <= 1'b0;
            tx_wdata     <= '0;
            rx_pop       <= 1'b0;
        end else begin
            // Default strobes
            tx_push <= 1'b0;
            rx_pop  <= 1'b0;

            // Sticky interrupt capture
            irq_stat[0] <= irq_stat[0] | tx_empty;
            irq_stat[1] <= irq_stat[1] | rx_valid;
            irq_stat[2] <= irq_stat[2] | (rx_error != ERR_NONE);

            if (apb_write) begin
                case (paddr)
                    RegCfg: begin
                        cfg_reg.baud_div  <= pwdata[0+:BAUD_DIV_WIDTH];
                        cfg_reg.parity    <= parity_mode_e'(pwdata[17:16]);
                        cfg_reg.stop_bits <= stop_bits_e'(pwdata[18]);
                        cfg_reg.loopback  <= pwdata[19];
                        cfg_reg.tx_en     <= pwdata[20];
                        cfg_reg.rx_en     <= pwdata[21];
                    end
                    RegTxData: begin
                        tx_wdata <= pwdata[DATA_W-1:0];
                        tx_push  <= 1'b1;
                    end
                    RegIrqEn:   irq_en   <= pwdata[2:0];
                    RegIrqStat: irq_stat <= irq_stat & ~pwdata[2:0]; // W1C
                    default: ;
                endcase
            end

            if (apb_read && paddr == RegRxData)
                rx_pop <= 1'b1;
        end
    end

    // -----------------------------------------------------------------------
    // APB read path
    // -----------------------------------------------------------------------

    always_comb begin
        prdata = '0;
        case (paddr)
            RegCfg: begin
                prdata[0+:BAUD_DIV_WIDTH] = cfg_reg.baud_div;
                prdata[17:16]             = cfg_reg.parity;
                prdata[18]                = cfg_reg.stop_bits;
                prdata[19]                = cfg_reg.loopback;
                prdata[20]                = cfg_reg.tx_en;
                prdata[21]                = cfg_reg.rx_en;
            end
            RegStatus:   prdata[$bits(uart_status_t)-1:0] = status;
            RegRxData:  prdata[DATA_W-1:0]               = rx_rdata;
            RegIrqEn:   prdata[2:0]                      = irq_en;
            RegIrqStat: prdata[2:0]                      = irq_stat;
            default:      prdata = '0;
        endcase
    end

    // -----------------------------------------------------------------------
    // Interrupt generation
    // -----------------------------------------------------------------------

    assign irq = |(irq_stat & irq_en);

    // -----------------------------------------------------------------------
    // Loopback mux (override rxd with txd when loopback is enabled)
    // -----------------------------------------------------------------------

    /// @brief Effective RX input after loopback mux
    logic rxd_effective;
    assign rxd_effective = cfg_reg.loopback ? txd : rxd;

endmodule
