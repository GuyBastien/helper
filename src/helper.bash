# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GuyBastien
# Otokonpletman pou helper
_helper() {
    local kom
    kom=$(python3 -c 'import sys; sys.argv=["x"]; sys.path.insert(0,"/usr/lib/helper")
import helper as h
print(" ".join(n for a in h.ACTIONS.values() for n in a["names"]))' 2>/dev/null)
    [ "$COMP_CWORD" -eq 1 ] && COMPREPLY=($(compgen -W "$kom ede aide help vesyon" -- "${COMP_WORDS[1]}"))
}
complete -F _helper helper
