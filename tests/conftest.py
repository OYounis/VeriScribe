"""Shared pytest fixtures for VeriScribe tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from veriscribe.config import VeriScribeConfig


@pytest.fixture()
def sample_config() -> VeriScribeConfig:
    """Return a minimal valid configuration for testing."""
    return VeriScribeConfig()


@pytest.fixture()
def sample_sv_module() -> str:
    """Return a small SystemVerilog module source with Doxygen comments."""
    return """\
/// @brief A simple counter module.
///
/// @param WIDTH Bit-width of the counter.
module counter #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst_n,
    input  logic             en,
    output logic [WIDTH-1:0] count
);

    /// @brief Counter register.
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            count <= '0;
        else if (en)
            count <= count + 1;
    end

endmodule
"""


@pytest.fixture()
def sample_sv_class() -> str:
    """Return a small SystemVerilog class source with Doxygen comments."""
    return """\
/// @brief Base transaction class.
///
/// @details Provides address and data fields for bus transactions.
class base_transaction;
    /// @brief Transaction address.
    rand bit [31:0] addr;

    /// @brief Transaction data payload.
    rand bit [63:0] data;

    /// @brief Constrain address to valid range.
    constraint addr_range {
        addr inside {[32'h0000_0000:32'h0000_FFFF]};
    }

    /// @brief Convert transaction to string.
    /// @return Formatted string representation.
    function string to_string();
        return $sformatf("addr=0x%08h data=0x%016h", addr, data);
    endfunction
endclass
"""


@pytest.fixture()
def tmp_output_dir(tmp_path: Path) -> Path:
    """Return a temporary output directory for test builds."""
    out = tmp_path / "output"
    out.mkdir()
    return out
