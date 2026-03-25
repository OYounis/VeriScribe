/// @file pkg_common.sv
/// @brief Common types and utilities for the SoC
/// @author ASIC Team
/// @version 1.0.0
/// @since 0.1.0

/// @brief Common types and utility functions used across the design
package pkg_common;

    /// @brief Transaction types supported by the bus
    typedef enum logic [2:0] {
        TXN_READ    = 3'b000, //!< Read transaction
        TXN_WRITE   = 3'b001, //!< Write transaction
        TXN_BURST   = 3'b010, //!< Burst transfer
        TXN_ATOMIC  = 3'b011, //!< Atomic read-modify-write
        TXN_FENCE   = 3'b100  //!< Memory fence
    } txn_type_e;

    /// @brief Address width parameter
    parameter int ADDR_WIDTH = 32;

    /// @brief Data width parameter
    parameter int DATA_WIDTH = 64;

    /// @brief Address type
    typedef logic [ADDR_WIDTH-1:0] addr_t;

    /// @brief Data type
    typedef logic [DATA_WIDTH-1:0] data_t;

    /// @brief Bus request structure
    /// @note Used for both master and slave interfaces
    typedef struct packed {
        addr_t      addr;    //!< Transaction address
        data_t      data;    //!< Transaction data
        txn_type_e  txn_type;//!< Transaction type
        logic [7:0] byte_en; //!< Byte enable mask
        logic       valid;   //!< Request valid signal
    } bus_req_t;

    /// @brief Bus response structure
    typedef struct packed {
        data_t      data;    //!< Response data
        logic [1:0] resp;    //!< Response code (00=OK, 01=ERR, 10=RETRY)
        logic       valid;   //!< Response valid
    } bus_resp_t;

    /// @brief Calculate parity over a data word
    /// @param[in] data Input data word
    /// @return Single-bit even parity
    function automatic logic calc_parity(input data_t data);
        return ^data;
    endfunction

    /// @brief Log2 ceiling function
    /// @param[in] n Input value (must be > 0)
    /// @return Ceiling of log2(n)
    function automatic int clog2(input int n);
        int result = 0;
        n = n - 1;
        while (n > 0) begin
            result++;
            n = n >> 1;
        end
        return result;
    endfunction

endpackage
