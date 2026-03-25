---
title: "uart_pkg"
kind: "package"
---

# Package: uart_pkg










## Typedefs

| Name | Type | Description |
|------|------|-------------|
| `parity_mode_e` | `enum{PARITY_NONE=2'd0,PARITY_ODD=2'd1,PARITY_EVEN=2'd2,PARITY_MARK=2'd3}uart_pkg::parity_mode_e` | Parity mode selection |
| `stop_bits_e` | `enum{STOP_1=1'd0,STOP_2=1'd1}uart_pkg::stop_bits_e` | Number of stop bits |
| `uart_error_e` | `enum{ERR_NONE=3'd0,ERR_FRAMING=3'd1,ERR_PARITY=3'd2,ERR_OVERRUN=3'd4}uart_pkg::uart_error_e` | UART frame error flags |
| `uart_cfg_t` | `struct packed{logic[15:0] baud_div;uart_pkg::parity_mode_e parity;uart_pkg::stop_bits_e stop_bits;logic loopback;logic tx_en;logic rx_en;}uart_pkg::s$1` | UART configuration register (packed, register-file friendly) |
| `uart_status_t` | `struct packed{logic tx_empty;logic tx_full;logic rx_empty;logic rx_full;logic tx_busy;logic rx_busy;}uart_pkg::s$2` | UART status register (read-only from software) |






## Functions


### `calc_baud_div`

Compute the baud-rate clock divisor


### `odd_parity8`

Compute odd parity over 8 data bits



