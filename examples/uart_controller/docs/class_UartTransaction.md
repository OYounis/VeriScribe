---
title: "UartTransaction"
kind: "class"
base_class: "UartTransactionBase"
---

# Class: UartTransaction



**Extends:** [UartTransactionBase](class_UartTransactionBase.md)

> Concrete UART data transaction — one transferred byte




Captures a single UART byte along with the framing parameters that were
active when it was sent or received.  Used by both the driver and the
monitor to exchange data with the scoreboard.

Example usage:
```systemverilog
UartTransaction txn = new(.data(8'h41), .parity(uart_pkg::PARITY_ODD));
$display("%s", txn.to_string());
```



<details>
<summary>Class Diagram</summary>

<svg id="my-svg" width="100%" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" class="classDiagram" style="max-width: 881.117px; background-color: white;" viewBox="0 0 881.1171875 642" role="graphics-document document" aria-roledescription="class"><style>#my-svg{font-family:"trebuchet ms",verdana,arial,sans-serif;font-size:16px;fill:#333;}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#my-svg .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#my-svg .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#my-svg .error-icon{fill:#552222;}#my-svg .error-text{fill:#552222;stroke:#552222;}#my-svg .edge-thickness-normal{stroke-width:1px;}#my-svg .edge-thickness-thick{stroke-width:3.5px;}#my-svg .edge-pattern-solid{stroke-dasharray:0;}#my-svg .edge-thickness-invisible{stroke-width:0;fill:none;}#my-svg .edge-pattern-dashed{stroke-dasharray:3;}#my-svg .edge-pattern-dotted{stroke-dasharray:2;}#my-svg .marker{fill:#333333;stroke:#333333;}#my-svg .marker.cross{stroke:#333333;}#my-svg svg{font-family:"trebuchet ms",verdana,arial,sans-serif;font-size:16px;}#my-svg p{margin:0;}#my-svg g.classGroup text{fill:#9370DB;stroke:none;font-family:"trebuchet ms",verdana,arial,sans-serif;font-size:10px;}#my-svg g.classGroup text .title{font-weight:bolder;}#my-svg .cluster-label text{fill:#333;}#my-svg .cluster-label span{color:#333;}#my-svg .cluster-label span p{background-color:transparent;}#my-svg .cluster rect{fill:#ffffde;stroke:#aaaa33;stroke-width:1px;}#my-svg .cluster text{fill:#333;}#my-svg .cluster span{color:#333;}#my-svg .nodeLabel,#my-svg .edgeLabel{color:#131300;}#my-svg .edgeLabel .label rect{fill:#ECECFF;}#my-svg .label text{fill:#131300;}#my-svg .labelBkg{background:#ECECFF;}#my-svg .edgeLabel .label span{background:#ECECFF;}#my-svg .classTitle{font-weight:bolder;}#my-svg .node rect,#my-svg .node circle,#my-svg .node ellipse,#my-svg .node polygon,#my-svg .node path{fill:#ECECFF;stroke:#9370DB;stroke-width:1px;}#my-svg .divider{stroke:#9370DB;stroke-width:1;}#my-svg g.clickable{cursor:pointer;}#my-svg g.classGroup rect{fill:#ECECFF;stroke:#9370DB;}#my-svg g.classGroup line{stroke:#9370DB;stroke-width:1;}#my-svg .classLabel .box{stroke:none;stroke-width:0;fill:#ECECFF;opacity:0.5;}#my-svg .classLabel .label{fill:#9370DB;font-size:10px;}#my-svg .relation{stroke:#333333;stroke-width:1;fill:none;}#my-svg .dashed-line{stroke-dasharray:3;}#my-svg .dotted-line{stroke-dasharray:1 2;}#my-svg #compositionStart,#my-svg .composition{fill:#333333!important;stroke:#333333!important;stroke-width:1;}#my-svg #compositionEnd,#my-svg .composition{fill:#333333!important;stroke:#333333!important;stroke-width:1;}#my-svg #dependencyStart,#my-svg .dependency{fill:#333333!important;stroke:#333333!important;stroke-width:1;}#my-svg #dependencyStart,#my-svg .dependency{fill:#333333!important;stroke:#333333!important;stroke-width:1;}#my-svg #extensionStart,#my-svg .extension{fill:transparent!important;stroke:#333333!important;stroke-width:1;}#my-svg #extensionEnd,#my-svg .extension{fill:transparent!important;stroke:#333333!important;stroke-width:1;}#my-svg #aggregationStart,#my-svg .aggregation{fill:transparent!important;stroke:#333333!important;stroke-width:1;}#my-svg #aggregationEnd,#my-svg .aggregation{fill:transparent!important;stroke:#333333!important;stroke-width:1;}#my-svg #lollipopStart,#my-svg .lollipop{fill:#ECECFF!important;stroke:#333333!important;stroke-width:1;}#my-svg #lollipopEnd,#my-svg .lollipop{fill:#ECECFF!important;stroke:#333333!important;stroke-width:1;}#my-svg .edgeTerminals{font-size:11px;line-height:initial;}#my-svg .classTitleText{text-anchor:middle;font-size:18px;fill:#333;}#my-svg .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#my-svg .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#my-svg :root{--mermaid-font-family:"trebuchet ms",verdana,arial,sans-serif;}</style><g><defs><marker id="my-svg_class-aggregationStart" class="marker aggregation class" refX="18" refY="7" markerWidth="190" markerHeight="240" orient="auto"><path d="M 18,7 L9,13 L1,7 L9,1 Z"/></marker></defs><defs><marker id="my-svg_class-aggregationEnd" class="marker aggregation class" refX="1" refY="7" markerWidth="20" markerHeight="28" orient="auto"><path d="M 18,7 L9,13 L1,7 L9,1 Z"/></marker></defs><defs><marker id="my-svg_class-extensionStart" class="marker extension class" refX="18" refY="7" markerWidth="190" markerHeight="240" orient="auto"><path d="M 1,7 L18,13 V 1 Z"/></marker></defs><defs><marker id="my-svg_class-extensionEnd" class="marker extension class" refX="1" refY="7" markerWidth="20" markerHeight="28" orient="auto"><path d="M 1,1 V 13 L18,7 Z"/></marker></defs><defs><marker id="my-svg_class-compositionStart" class="marker composition class" refX="18" refY="7" markerWidth="190" markerHeight="240" orient="auto"><path d="M 18,7 L9,13 L1,7 L9,1 Z"/></marker></defs><defs><marker id="my-svg_class-compositionEnd" class="marker composition class" refX="1" refY="7" markerWidth="20" markerHeight="28" orient="auto"><path d="M 18,7 L9,13 L1,7 L9,1 Z"/></marker></defs><defs><marker id="my-svg_class-dependencyStart" class="marker dependency class" refX="6" refY="7" markerWidth="190" markerHeight="240" orient="auto"><path d="M 5,7 L9,13 L1,7 L9,1 Z"/></marker></defs><defs><marker id="my-svg_class-dependencyEnd" class="marker dependency class" refX="13" refY="7" markerWidth="20" markerHeight="28" orient="auto"><path d="M 18,7 L9,13 L14,7 L9,1 Z"/></marker></defs><defs><marker id="my-svg_class-lollipopStart" class="marker lollipop class" refX="13" refY="7" markerWidth="190" markerHeight="240" orient="auto"><circle fill="transparent" cx="7" cy="7" r="6"/></marker></defs><defs><marker id="my-svg_class-lollipopEnd" class="marker lollipop class" refX="1" refY="7" markerWidth="190" markerHeight="240" orient="auto"><circle fill="transparent" cx="7" cy="7" r="6"/></marker></defs><g class="root"><g class="clusters"/><g class="edgePaths"><path d="M724.605,424.809L724.712,423.507C724.82,422.206,725.035,419.603,724.95,414.135C724.866,408.667,724.482,400.333,724.29,396.167L724.098,392" id="id_UartTransactionBase_UartTransaction_1" class="edge-thickness-normal edge-pattern-solid relation" style=";;;" data-edge="true" data-et="edge" data-id="id_UartTransactionBase_UartTransaction_1" data-points="W3sieCI6NzIzLjE4Mzg4NDI5NzUyMDYsInkiOjQ0Mn0seyJ4Ijo3MjUuMjUsInkiOjQxN30seyJ4Ijo3MjQuMDk3OTI2MjY3MjgxMSwieSI6MzkyfV0=" marker-start="url(#my-svg_class-extensionStart)"/><path d="M706.402,392L706.21,396.167C706.018,400.333,705.634,408.667,705.704,416.003C705.774,423.34,706.298,429.68,706.56,432.85L706.822,436.02" id="id_UartTransaction_UartTransactionBase_2" class="edge-thickness-normal edge-pattern-dashed relation" style=";;;" data-edge="true" data-et="edge" data-id="id_UartTransaction_UartTransactionBase_2" data-points="W3sieCI6NzA2LjQwMjA3MzczMjcxODksInkiOjM5Mn0seyJ4Ijo3MDUuMjUsInkiOjQxN30seyJ4Ijo3MDcuMzE2MTE1NzAyNDc5NCwieSI6NDQyfV0=" marker-end="url(#my-svg_class-dependencyEnd)"/></g><g class="edgeLabels"><g class="edgeLabel"><g class="label" data-id="id_UartTransactionBase_UartTransaction_1" transform="translate(0, 0)"><foreignObject width="0" height="0"><div xmlns="http://www.w3.org/1999/xhtml" class="labelBkg" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 200px; text-align: center;"><span class="edgeLabel"></span></div></foreignObject></g></g><g class="edgeLabel"><g class="label" data-id="id_UartTransaction_UartTransactionBase_2" transform="translate(0, 0)"><foreignObject width="0" height="0"><div xmlns="http://www.w3.org/1999/xhtml" class="labelBkg" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 200px; text-align: center;"><span class="edgeLabel"></span></div></foreignObject></g></g></g><g class="nodes"><g class="node default" id="classId-UartScoreboard-0" transform="translate(257.69140625, 200)"><g class="basic label-container"><path d="M-249.69140625 -192 L249.69140625 -192 L249.69140625 192 L-249.69140625 192" stroke="none" stroke-width="0" fill="#ECECFF" style=""/><path d="M-249.69140625 -192 C-82.91189971965107 -192, 83.86760681069785 -192, 249.69140625 -192 M-249.69140625 -192 C-80.45653813266748 -192, 88.77832998466505 -192, 249.69140625 -192 M249.69140625 -192 C249.69140625 -111.53653213206016, 249.69140625 -31.07306426412032, 249.69140625 192 M249.69140625 -192 C249.69140625 -94.01380892737943, 249.69140625 3.9723821452411414, 249.69140625 192 M249.69140625 192 C134.21898522693084 192, 18.74656420386168 192, -249.69140625 192 M249.69140625 192 C65.05315244543806 192, -119.58510135912388 192, -249.69140625 192 M-249.69140625 192 C-249.69140625 99.7951430389224, -249.69140625 7.590286077844809, -249.69140625 -192 M-249.69140625 192 C-249.69140625 76.21440677862023, -249.69140625 -39.57118644275954, -249.69140625 -192" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g><g class="annotation-group text" transform="translate(0, -168)"/><g class="label-group text" transform="translate(-60.4609375, -168)"><g class="label" style="font-weight: bolder" transform="translate(0,-12)"><foreignObject width="120.921875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 151px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>UartScoreboard</p></span></div></foreignObject></g></g><g class="members-group text" transform="translate(-237.69140625, -120)"><g class="label" style="" transform="translate(0,-12)"><foreignObject width="92.9375" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 139px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+string name</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,12)"><foreignObject width="414.921875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 431px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+uart_scoreboard_pkg::UartScoreboard::T$[$] expected_q</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,36)"><foreignObject width="392.6875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 412px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+uart_scoreboard_pkg::UartScoreboard::T$[$] actual_q</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,60)"><foreignObject width="181.921875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 218px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+int unsigned pass_count</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,84)"><foreignObject width="168.578125" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 212px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+int unsigned fail_count</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,108)"><foreignObject width="205.0625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 242px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+int unsigned pending_count</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,132)"><foreignObject width="87.609375" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 134px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+bit verbose</p></span></div></foreignObject></g></g><g class="methods-group text" transform="translate(-237.69140625, 72)"><g class="label" style="" transform="translate(0,-12)"><foreignObject width="83.15625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 133px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+void new()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,12)"><foreignObject width="161.421875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 204px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+void write_expected()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,36)"><foreignObject width="139.171875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 186px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+void write_actual()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,60)"><foreignObject width="83.140625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 133px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+bit report()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,84)"><foreignObject width="151.625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 195px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+void _try_compare()</p></span></div></foreignObject></g></g><g class="divider" style=""><path d="M-249.69140625 -144 C-113.35273382701126 -144, 22.985938595977473 -144, 249.69140625 -144 M-249.69140625 -144 C-135.9575038349202 -144, -22.223601419840378 -144, 249.69140625 -144" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g><g class="divider" style=""><path d="M-249.69140625 48 C-141.74296788021508 48, -33.794529510430124 48, 249.69140625 48 M-249.69140625 48 C-135.85720860709012 48, -22.02301096418023 48, 249.69140625 48" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g></g><g class="node default" id="classId-UartTransaction-1" transform="translate(715.25, 200)"><g class="basic label-container"><path d="M-157.8671875 -192 L157.8671875 -192 L157.8671875 192 L-157.8671875 192" stroke="none" stroke-width="0" fill="#ECECFF" style=""/><path d="M-157.8671875 -192 C-51.92586415062584 -192, 54.01545919874832 -192, 157.8671875 -192 M-157.8671875 -192 C-77.05824119719745 -192, 3.750705105605107 -192, 157.8671875 -192 M157.8671875 -192 C157.8671875 -98.82136227330618, 157.8671875 -5.642724546612357, 157.8671875 192 M157.8671875 -192 C157.8671875 -50.02807234115278, 157.8671875 91.94385531769444, 157.8671875 192 M157.8671875 192 C87.72181379226781 192, 17.57644008453562 192, -157.8671875 192 M157.8671875 192 C51.83019452694306 192, -54.20679844611388 192, -157.8671875 192 M-157.8671875 192 C-157.8671875 55.97419614188922, -157.8671875 -80.05160771622155, -157.8671875 -192 M-157.8671875 192 C-157.8671875 76.28681845274986, -157.8671875 -39.42636309450029, -157.8671875 -192" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g><g class="annotation-group text" transform="translate(0, -168)"/><g class="label-group text" transform="translate(-60.90625, -168)"><g class="label" style="font-weight: bolder" transform="translate(0,-12)"><foreignObject width="121.8125" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 153px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>UartTransaction</p></span></div></foreignObject></g></g><g class="members-group text" transform="translate(-145.8671875, -120)"><g class="label" style="" transform="translate(0,-12)"><foreignObject width="108.96875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 157px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+logic[7:0] data</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,12)"><foreignObject width="229.921875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 267px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+uart_pkg::parity_mode_e parity</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,36)"><foreignObject width="230.828125" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 264px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+uart_pkg::stop_bits_e stop_bits</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,60)"><foreignObject width="111.625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 162px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+logic parity_bit</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,84)"><foreignObject width="229" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 265px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+uart_pkg::uart_error_e rx_error</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,108)"><foreignObject width="63.59375" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 118px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+bit is_tx</p></span></div></foreignObject></g></g><g class="methods-group text" transform="translate(-145.8671875, 48)"><g class="label" style="" transform="translate(0,-12)"><foreignObject width="83.15625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 133px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+void new()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,12)"><foreignObject width="172.09375" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 215px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+void _compute_parity()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,36)"><foreignObject width="109.828125" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 155px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+bit has_error()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,60)"><foreignObject width="124.9375" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 171px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+string to_string()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,84)"><foreignObject width="103.59375" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 150px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+bit compare()</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,108)"><foreignObject width="212.390625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 247px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+UartTransactionBase clone()</p></span></div></foreignObject></g></g><g class="divider" style=""><path d="M-157.8671875 -144 C-59.960053742184286 -144, 37.94708001563143 -144, 157.8671875 -144 M-157.8671875 -144 C-51.29747422511521 -144, 55.27223904976958 -144, 157.8671875 -144" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g><g class="divider" style=""><path d="M-157.8671875 24 C-36.33210153184454 24, 85.20298443631091 24, 157.8671875 24 M-157.8671875 24 C-39.91619707722333 24, 78.03479334555334 24, 157.8671875 24" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g></g><g class="node default" id="classId-UartTransactionBase-2" transform="translate(715.25, 538)"><g class="basic label-container"><path d="M-125.171875 -96 L125.171875 -96 L125.171875 96 L-125.171875 96" stroke="none" stroke-width="0" fill="#ECECFF" style=""/><path d="M-125.171875 -96 C-33.149345281409865 -96, 58.87318443718027 -96, 125.171875 -96 M-125.171875 -96 C-34.41081953235886 -96, 56.350235935282285 -96, 125.171875 -96 M125.171875 -96 C125.171875 -39.3969298940946, 125.171875 17.206140211810805, 125.171875 96 M125.171875 -96 C125.171875 -46.49792775182016, 125.171875 3.004144496359686, 125.171875 96 M125.171875 96 C26.28519450890886 96, -72.60148598218228 96, -125.171875 96 M125.171875 96 C45.1695663656992 96, -34.832742268601606 96, -125.171875 96 M-125.171875 96 C-125.171875 48.31677500114981, -125.171875 0.6335500022996143, -125.171875 -96 M-125.171875 96 C-125.171875 56.75705993074115, -125.171875 17.5141198614823, -125.171875 -96" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g><g class="annotation-group text" transform="translate(-37.359375, -72)"><g class="label" style="" transform="translate(0,-12)"><foreignObject width="74.71875" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 116px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>«abstract»</p></span></div></foreignObject></g></g><g class="label-group text" transform="translate(-80.03125, -48)"><g class="label" style="font-weight: bolder" transform="translate(0,-12)"><foreignObject width="160.0625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 185px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>UartTransactionBase</p></span></div></foreignObject></g></g><g class="members-group text" transform="translate(-113.171875, 0)"><g class="label" style="" transform="translate(0,-12)"><foreignObject width="142.78125" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 187px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+int unsigned txn_id</p></span></div></foreignObject></g><g class="label" style="" transform="translate(0,12)"><foreignObject width="146.3125" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 201px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+realtime created_at</p></span></div></foreignObject></g></g><g class="methods-group text" transform="translate(-113.171875, 72)"><g class="label" style="" transform="translate(0,-12)"><foreignObject width="83.15625" height="24"><div xmlns="http://www.w3.org/1999/xhtml" style="display: table-cell; white-space: nowrap; line-height: 1.5; max-width: 133px; text-align: center;"><span class="nodeLabel markdown-node-label" style=""><p>+void new()</p></span></div></foreignObject></g></g><g class="divider" style=""><path d="M-125.171875 -24 C-66.84881409379955 -24, -8.525753187599094 -24, 125.171875 -24 M-125.171875 -24 C-30.789072481239614 -24, 63.59373003752077 -24, 125.171875 -24" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g><g class="divider" style=""><path d="M-125.171875 48 C-38.23456821822222 48, 48.702738563555556 48, 125.171875 48 M-125.171875 48 C-73.3001495749431 48, -21.428424149886197 48, 125.171875 48" stroke="#9370DB" stroke-width="1.3" fill="none" stroke-dasharray="0 0" style=""/></g></g></g></g></g></svg>

</details>



## Properties

| Visibility | Type | Name | Rand | Description |
|------------|------|------|------|-------------|
| public | `logic[7:0]` | `data` |  |  |
| public | `uart_pkg::parity_mode_e` | `parity` |  |  |
| public | `uart_pkg::stop_bits_e` | `stop_bits` |  |  |
| public | `logic` | `parity_bit` |  |  |
| public | `uart_pkg::uart_error_e` | `rx_error` |  |  |
| public | `bit` | `is_tx` |  |  |




## Methods


### `new`



**Returns:** `void`

Create a new UART transaction




### `_compute_parity`



**Returns:** `void`

Compute and store the parity bit based on data and parity mode




### `has_error`



**Returns:** `bit`

Return true if the receiver reported any error for this byte




### `to_string`

*virtual*

**Returns:** `string`






### `compare`

*virtual*

**Returns:** `bit`






### `clone`

*virtual*

**Returns:** `UartTransactionBase`













## Source

```systemverilog

/// @brief Concrete UART data transaction — one transferred byte
///
/// Captures a single UART byte along with the framing parameters that were
/// active when it was sent or received.  Used by both the driver and the
/// monitor to exchange data with the scoreboard.
///
/// Example usage:
/// ```systemverilog
/// UartTransaction txn = new(.data(8'h41), .parity(uart_pkg::PARITY_ODD));
/// $display("%s", txn.to_string());
/// ```
class UartTransaction extends UartTransactionBase;
    // -----------------------------------------------------------------------
    // Fields
    // -----------------------------------------------------------------------
    /// @brief Data byte being transferred
    logic [7:0] data;
    /// @brief Parity mode used when this transaction was framed
    parity_mode_e parity;
    /// @brief Stop-bit count used when this transaction was framed
    stop_bits_e stop_bits;
    /// @brief Computed parity bit (1 = mark, 0 = space)
    logic parity_bit;
    /// @brief Error flags reported by the receiver (ERR_NONE on TX side)
    uart_error_e rx_error;
    /// @brief Direction: 1 = TX (outgoing), 0 = RX (incoming)
    bit is_tx;
    // -----------------------------------------------------------------------
    // Constructor
    // -----------------------------------------------------------------------
    /// @brief Create a new UART transaction
    /// @param[in] data       Data byte (default 0x00)
    /// @param[in] parity     Parity mode (default PARITY_NONE)
    /// @param[in] stop_bits  Stop bit count (default STOP_1)
    /// @param[in] is_tx      Direction flag (default 1 = TX)
    function new(
        logic [7:0]   data      = 8'h00,
        parity_mode_e parity    = PARITY_NONE,
        stop_bits_e   stop_bits = STOP_1,
        bit           is_tx     = 1
    );
        super.new();
        this.data      = data;
        this.parity    = parity;
        this.stop_bits = stop_bits;
        this.is_tx     = is_tx;
        this.rx_error  = ERR_NONE;
        _compute_parity();
    endfunction
    // -----------------------------------------------------------------------
    // Methods
    // -----------------------------------------------------------------------
    /// @brief Compute and store the parity bit based on data and parity mode
    function void _compute_parity();
        case (parity)
            PARITY_ODD:  parity_bit = odd_parity8(data);
            PARITY_EVEN: parity_bit = ^data;
            PARITY_MARK: parity_bit = 1'b1;
            default:     parity_bit = 1'b0;
        endcase
    endfunction
    /// @brief Return true if the receiver reported any error for this byte
    function bit has_error();
        return (rx_error != ERR_NONE);
    endfunction
    // -----------------------------------------------------------------------
    // Virtual overrides
    // -----------------------------------------------------------------------
    /// @brief Serialise this transaction to a readable string
    virtual function string to_string();
        return $sformatf(
            "[%0d] %s data=0x%02h parity=%s stop=%s err=%s @%0t",
            txn_id,
            is_tx ? "TX" : "RX",
            data,
            parity.name(),
            stop_bits.name(),
            rx_error.name(),
            created_at
        );
    endfunction
    /// @brief Deep-compare two UART transactions
    ///
    /// Only data and framing are compared; direction and timestamps are ignored.
    ///
    /// @param[in] other  Object to compare against (must be a UartTransaction)
    /// @return 1 if all payload fields match, 0 otherwise
    virtual function bit compare(UartTransactionBase other);
        UartTransaction o;
        if (!$cast(o, other)) return 0;
        return (data      == o.data)      &&
               (parity    == o.parity)    &&
               (stop_bits == o.stop_bits) &&
               (rx_error  == o.rx_error);
    endfunction
    /// @brief Deep-copy this transaction
    virtual function UartTransactionBase clone();
        UartTransaction c = new(data, parity, stop_bits, is_tx);
        c.rx_error = this.rx_error;
        return c;
    endfunction
endclass
```

