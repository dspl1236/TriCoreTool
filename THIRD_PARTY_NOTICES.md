# Third-Party Notices

TriCoreTool is MIT-licensed (see `LICENSE`). It includes code derived from, or
data taken from, the projects below. Each is MIT- or BSD-licensed; their notices
are reproduced or referenced here as those licences require.

## LamboTool (MIT) — BCB Type1 decoder/encoder, SGO container parser

`tricoretool/bcb_type1.py` (verbatim), `tricoretool/bcb.py` (subset) and
`tricoretool/sgo_container.py` are vendored from LamboTool @ `7ad9aaa`
(same author, dspl1236; MIT). The BCB Type1 format was worked out clean-room
from flash data alone; see `docs/bcb_type1_format.md`.

## MESevenTool (MIT) and lsdlsd88/TCU-FRF-SGO-UNPACKER (MIT) — SGO container layout

LamboTool's SGO container parser (vendored here as `tricoretool/sgo_container.py`)
is itself vendored from `meseventool/sgo.py` (MESevenTool, dspl1236, MIT —
<https://github.com/dspl1236/MESevenTool>), a port of `sgo_unpack.py` from
<https://github.com/lsdlsd88/TCU-FRF-SGO-UNPACKER> (MIT), verified against the
original `SGO Extract.exe` (2013). Only the container layout (header, IDENT,
block descriptor table) is reused.

## bri3d/VW_Flash (BSD 2-Clause) — FRF key, AES key/IV, LZSS reference

`data/frf.key` and the Simos18 / MED17.1.62 AES-128-CBC key and IV in
`tricoretool/frf_extract.py` come from <https://github.com/bri3d/VW_Flash>, and
its LZSS decompressor was adapted from the same project.

> BSD 2-Clause License
>
> Copyright (c) 2022-2024, Brian Ledbetter and contributors
> All rights reserved.
>
> Redistribution and use in source and binary forms, with or without
> modification, are permitted provided that the following conditions are met:
>
> 1. Redistributions of source code must retain the above copyright notice,
>    this list of conditions and the following disclaimer.
> 2. Redistributions in binary form must reproduce the above copyright notice,
>    this list of conditions and the following disclaimer in the documentation
>    and/or other materials provided with the distribution.
>
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
> AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
> IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
> DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
> FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
> DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
> SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
> CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
> OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
> OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

## magical/nlzss (MIT) — LZSS algorithm

The LZSS decoding algorithm in `tricoretool/frf_extract.py` was adapted from
<https://github.com/magical/nlzss> (MIT).

## ConnorHowell/medc17-checksum-tool (MIT) — checksum correction

`tricoretool/checksum.py` and `tricoretool/checksum_correction.py` are based on
<https://github.com/ConnorHowell/medc17-checksum-tool> (MIT); checksum
correction uses the built-in port in `checksum.py`, or calls into a clone of
that tool at runtime when one is present.

## History note: prj/unpacksgo (AGPL-3.0)

TriCoreTool releases **up to and including v0.8.0** shipped
`tricoretool/sgo_unpack.py` as a port of <https://github.com/prj/unpacksgo>
(AGPL-3.0); that file in those versions is AGPL-3.0. From the release after
v0.8.0 it is a new implementation on the MIT components above, and no
unpacksgo code remains.
