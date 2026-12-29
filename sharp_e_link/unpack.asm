; PC-E500 / E500S. BASIC reserves through BFBFF before CALL &BFA00.
; All writes to the payload are bounded by I. BFBFC..E save X, BFBFF is status.
    pre_on
    org $bfa00
entry:
    pushs ba
    pushs i
    pushs x
    pushs y
    mv a,($fb)
    pushs a
    and ($fb),$7f
    mv ba,($60)
    pushs ba
    mv ba,($62)
    pushs ba
    mv ba,($64)
    pushs ba
    mv ba,($66)
    pushs ba
    mvw ($60),0
    mv ($67),0
    mv a,0
    mv [$bfbff],a
    mv y,DEST_ADDRESS
    mv i,OUTPUT_BYTES
; A serial buffer can hold a second copy of the first records. Look backwards
; for the last complete start marker with enough room for every encoded row.
; Le marqueur de la ligne 999 precede les donnees du programme BASIC.
find_start:
    mv x,SEARCH_LIMIT
find_prev:
    mv ($62),x
    mv a,($63)
    cmp a,$81
    jpc finish
    mv a,[--x]
    cmp a,'#'
    jrnz find_prev
    mv a,[--x]
    cmp a,TAG_TWO
    jrnz find_prev
    mv a,[--x]
    cmp a,TAG_ONE
    jrnz find_prev
    mv a,[--x]
    cmp a,'#'
    jrnz find_prev

scan:
    mv ($62),x
    mv a,($63)
    cmp a,PAGE_HIGH
    jpnc finish
    mv a,[x++]
    cmp a,'@'
    jrnz scan
; A REM length byte can itself equal '@'. Keep X on a possible second '@'.
    mv a,[x]
    cmp a,'Z'
    jrnz scan
    inc x
    mv a,[x++]
    cmp a,TAG_ONE
    jrnz scan
    mv a,[x++]
    cmp a,TAG_TWO
    jrnz scan
next_pair:
    mv ($62),x
    mv a,($63)
    cmp a,PAGE_HIGH
    jpnc finish
    mv a,[x++]
    cmp a,'!'
    jrz line_check
    cmp a,'*'
    jrz copy_run
    cmp a,'Q'
    jrz zeros4
    cmp a,'R'
    jrz zeros16
; Dictionary tokens: 0..9, S..Z. A..P are hex digits.
    cmp a,'0'
    jpc finish
    cmp a,'9'+1
    jrc short_digit
    cmp a,'S'
    jrc pair_high
    cmp a,'Z'+1
    jpnc finish
    sub a,'S'-10
    jr short_code
short_digit:
    sub a,'0'
short_code:
    mv ($62),x
    mv ($65),a
    mv ba,0
    mv a,($65)
    mv x,common_bytes
    add x,ba
    mv a,[x]
    mv x,($62)
    mv ($66),1
    jr unpack
common_bytes:
    db COMMON_BYTES
pair_high:
    mv ($66),1
    jr read_pair
zeros4:
    mv ($66),4
    jr zero_byte
zeros16:
    mv ($66),16
zero_byte:
    mv a,0
unpack:
    mv [y++],a
    add a,($60)
    mv ($60),a
    add a,($61)
    mv ($61),a
    dec i
    jrz verify
    dec ($66)
    jrnz zero_byte
    jp next_pair
; * followed by length minus four and two digits of backwards distance.
; X walks the previous output, including overlapping runs. I limits writes.
copy_run:
    mv a,[x++]
    sub a,'A'
    cmp a,16
    jrnc finish
    add a,4
    mv ($66),a
    mv ba,0
    mv a,[x++]
    jr read_pair
; Each !XY suffix checks the cumulative second sum at the line boundary.
line_check:
    mv ($66),0
    mv a,[x++]
read_pair:
    sub a,'A'
    cmp a,16
    jrnc finish
    add a,a
    add a,a
    add a,a
    add a,a
    mv ($65),a
    mv a,[x++]
    sub a,'A'
    cmp a,16
    jrnc finish
    or a,($65)
    test ($66),$ff
    jrz check_sum
    test ($66),$fe
    jrz unpack
    cmp a,0
    jrz finish
    mv [$bfbfc],x
    mv x,y
    sub x,ba
    mv ($62),x
    mv a,($63)
    cmp a,PAGE_HIGH
    jrc finish
    jrnz copy_byte
    mv a,($62)
    cmp a,DEST_LOW
    jrc finish
copy_byte:
    mv a,[x++]
    mv [y++],a
    add a,($60)
    mv ($60),a
    add a,($61)
    mv ($61),a
    dec i
    jrz verify
    dec ($66)
    jrnz copy_byte
    mv x,[$bfbfc]
    jp next_pair
check_sum:
    xor a,($61)
    jrnz finish
    inc ($67)
    jp scan
verify:
    mv a,($67)
    cmp a,LAST_LINE
    jrnz finish
    mv a,($60)
    cmp a,SUM_A
    jrnz finish
    mv a,($61)
    cmp a,SUM_B
    jrnz finish
    mv a,1
    mv [$bfbff],a
finish:
    pops ba
    mv ($66),ba
    pops ba
    mv ($64),ba
    pops ba
    mv ($62),ba
    pops ba
    mv ($60),ba
    pops a
    mv ($fb),a
    pops y
    pops x
    pops i
    pops ba
    rc
    retf
    end

