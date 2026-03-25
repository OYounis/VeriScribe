/// @file bus_if.sv
/// @brief Simple bus interface with configurable width

/// @brief Parameterized bus interface
/// @param ADDR_W Address width (default: 32)
/// @param DATA_W Data width (default: 64)
///
/// @mermaid
/// sequenceDiagram
///     participant M as Master
///     participant S as Slave
///     M->>S: req (addr, data, type)
///     S-->>M: resp (data, status)
///     M->>S: req (burst)
///     S-->>M: resp
///     S-->>M: resp
/// @endmermaid
interface bus_if #(
    parameter int ADDR_W = 32,
    parameter int DATA_W = 64
)(
    input logic clk,
    input logic rst_n
);

    logic [ADDR_W-1:0] addr;
    logic [DATA_W-1:0] wdata;
    logic [DATA_W-1:0] rdata;
    logic               valid;
    logic               ready;
    logic [2:0]         txn_type;
    logic [1:0]         resp;

    /// @brief Master modport -- drives requests
    modport master (
        output addr, wdata, valid, txn_type,
        input  rdata, ready, resp
    );

    /// @brief Slave modport -- responds to requests
    modport slave (
        input  addr, wdata, valid, txn_type,
        output rdata, ready, resp
    );

    /// @brief Monitor modport -- observes traffic (read-only)
    modport monitor (
        input addr, wdata, rdata, valid, ready, txn_type, resp
    );

endinterface
