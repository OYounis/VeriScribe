/// @brief Simple sub-module with configurable pipeline depth
/// @param WIDTH Data path width
/// @param DEPTH Pipeline depth
///
/// @wavedrom
/// {
///   "signal": [
///     {"name": "clk",      "wave": "p........"},
///     {"name": "data_in",  "wave": "x.=.=.=.x", "data": ["A", "B", "C"]},
///     {"name": "valid_in", "wave": "0.1....0."},
///     {},
///     {"name": "data_out", "wave": "x....=.=.=", "data": ["A", "B", "C"]},
///     {"name": "valid_out","wave": "0....1...."}
///   ],
///   "head": {"text": "Pipeline Timing (DEPTH=2)"}
/// }
module sub_module #(
    parameter int WIDTH = 32,
    parameter int DEPTH = 2
)(
    /// @port clk System clock
    input  logic             clk,
    /// @port rst_n Active-low reset
    input  logic             rst_n,
    /// @port data_in Input data bus
    input  logic [WIDTH-1:0] data_in,
    /// @port valid_in Input valid qualifier
    input  logic             valid_in,
    /// @port data_out Pipelined output data
    output logic [WIDTH-1:0] data_out,
    /// @port valid_out Pipelined output valid
    output logic             valid_out
);

    /// Pipeline register stages
    logic [WIDTH-1:0] pipe_data [DEPTH];
    logic             pipe_valid [DEPTH];

    /// @brief Pipeline register logic
    /// @note Implements DEPTH stages of registered pipeline
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (int i = 0; i < DEPTH; i++) begin
                pipe_data[i]  <= '0;
                pipe_valid[i] <= 1'b0;
            end
        end else begin
            pipe_data[0]  <= data_in;
            pipe_valid[0] <= valid_in;
            for (int i = 1; i < DEPTH; i++) begin
                pipe_data[i]  <= pipe_data[i-1];
                pipe_valid[i] <= pipe_valid[i-1];
            end
        end
    end

    assign data_out  = pipe_data[DEPTH-1];
    assign valid_out = pipe_valid[DEPTH-1];

endmodule
