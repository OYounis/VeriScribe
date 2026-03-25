/// @file top_module.sv
/// @brief Top-level SoC integration module
/// @author ASIC Team
/// @version 2.0.0
/// @since 0.3.0

/// @brief Top-level module integrating pipeline sub-modules and bus interface
///
/// This module instantiates two pipeline sub-modules and a bus interface,
/// providing full data-path and control connectivity for the SoC.
///
/// @param DATA_WIDTH Width of data buses (default: 64)
/// @param ADDR_WIDTH Width of address buses (default: 32)
/// @param PIPE_DEPTH Pipeline depth for sub-modules (default: 3)
/// @param NUM_MASTERS Number of bus masters (default: 2)
///
/// @wavedrom
/// {
///   "signal": [
///     {"name": "clk",       "wave": "p.........."},
///     {"name": "rst_n",     "wave": "01........."},
///     {"name": "data_in_a", "wave": "x..=.=.=..x", "data": ["D0","D1","D2"]},
///     {"name": "valid_a",   "wave": "0..1.....0."},
///     {},
///     {"name": "data_out_a","wave": "x.....=.=.=", "data": ["D0","D1","D2"]},
///     {"name": "valid_out_a","wave":"0.....1...."}
///   ],
///   "head": {"text": "Top Module Data Flow"}
/// }
///
/// @mermaid
/// graph TD
///     A[data_in_a] --> B[sub_module pipe_a]
///     C[data_in_b] --> D[sub_module pipe_b]
///     B --> E[data_out_a]
///     D --> F[data_out_b]
///     G[bus_if] --> B
///     G --> D
/// @endmermaid
module top_module #(
    parameter int DATA_WIDTH  = 64,
    parameter int ADDR_WIDTH  = 32,
    parameter int PIPE_DEPTH  = 3,
    parameter int NUM_MASTERS = 2
)(
    /// @port clk Primary system clock
    input  logic                    clk,
    /// @port rst_n Active-low asynchronous reset
    input  logic                    rst_n,
    /// @port data_in_a Channel A input data
    input  logic [DATA_WIDTH-1:0]   data_in_a,
    /// @port valid_in_a Channel A input valid
    input  logic                    valid_in_a,
    /// @port data_in_b Channel B input data
    input  logic [DATA_WIDTH-1:0]   data_in_b,
    /// @port valid_in_b Channel B input valid
    input  logic                    valid_in_b,
    /// @port data_out_a Channel A pipeline output
    output logic [DATA_WIDTH-1:0]   data_out_a,
    /// @port valid_out_a Channel A output valid
    output logic                    valid_out_a,
    /// @port data_out_b Channel B pipeline output
    output logic [DATA_WIDTH-1:0]   data_out_b,
    /// @port valid_out_b Channel B output valid
    output logic                    valid_out_b,
    /// @port bus_addr Bus address output
    output logic [ADDR_WIDTH-1:0]   bus_addr,
    /// @port bus_wdata Bus write data
    output logic [DATA_WIDTH-1:0]   bus_wdata,
    /// @port bus_rdata Bus read data input
    input  logic [DATA_WIDTH-1:0]   bus_rdata,
    /// @port bus_valid Bus transaction valid
    output logic                    bus_valid,
    /// @port bus_ready Bus ready from slave
    input  logic                    bus_ready,
    /// @port irq_out Interrupt request output
    output logic                    irq_out
);

    // -----------------------------------------------------------------------
    // Internal signals
    // -----------------------------------------------------------------------

    /// @brief Pipeline A completion flag
    logic pipe_a_done;

    /// @brief Pipeline B completion flag
    logic pipe_b_done;

    // -----------------------------------------------------------------------
    // Bus interface instantiation
    // -----------------------------------------------------------------------

    /// @brief Main bus interface instance
    bus_if #(
        .ADDR_W(ADDR_WIDTH),
        .DATA_W(DATA_WIDTH)
    ) u_bus (
        .clk   (clk),
        .rst_n (rst_n)
    );

    // -----------------------------------------------------------------------
    // Pipeline sub-module instances
    // -----------------------------------------------------------------------

    /// @brief Channel A pipeline
    sub_module #(
        .WIDTH(DATA_WIDTH),
        .DEPTH(PIPE_DEPTH)
    ) u_pipe_a (
        .clk       (clk),
        .rst_n     (rst_n),
        .data_in   (data_in_a),
        .valid_in  (valid_in_a),
        .data_out  (data_out_a),
        .valid_out (valid_out_a)
    );

    /// @brief Channel B pipeline
    sub_module #(
        .WIDTH(DATA_WIDTH),
        .DEPTH(PIPE_DEPTH)
    ) u_pipe_b (
        .clk       (clk),
        .rst_n     (rst_n),
        .data_in   (data_in_b),
        .valid_in  (valid_in_b),
        .data_out  (data_out_b),
        .valid_out (valid_out_b)
    );

    // -----------------------------------------------------------------------
    // Bus output logic
    // -----------------------------------------------------------------------

    assign bus_addr  = u_bus.addr;
    assign bus_wdata = u_bus.wdata;
    assign bus_valid = u_bus.valid;

    // -----------------------------------------------------------------------
    // Interrupt generation
    // -----------------------------------------------------------------------

    /// @brief Generate IRQ when both pipelines complete
    assign irq_out = pipe_a_done & pipe_b_done;
    assign pipe_a_done = valid_out_a;
    assign pipe_b_done = valid_out_b;

    // -----------------------------------------------------------------------
    // Assertions
    // -----------------------------------------------------------------------

    /// @brief Ensure valid is deasserted during reset
    assert property (@(posedge clk) !rst_n |-> !bus_valid)
        else $error("bus_valid asserted during reset");

    /// @brief Data stability check: data must not change while valid and not ready
    assert property (@(posedge clk) disable iff (!rst_n)
        (bus_valid && !bus_ready) |=> $stable(bus_wdata))
        else $warning("bus_wdata changed while waiting for ready");

endmodule
