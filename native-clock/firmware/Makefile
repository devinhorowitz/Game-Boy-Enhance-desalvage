# native clock block firmware -- ATtiny1626 (U20)
#
#   make                    build ncb-clock.hex (needs avr-gcc + the Microchip
#                           ATtiny DFP; point DFP at the unpacked atpack)
#   make check              regenerate + verify the speed table derivation
#   make flash PORT=...     erase+write+verify over SerialUPDI via pymcuprog
#   make fuses PORT=...     program SYSCFG1.SUT=0 (mandatory, see FLASHING.md)

MCU  := attiny1626
DFP  ?= /opt/attiny_dfp
PORT ?= /dev/ttyUSB0

CC      := avr-gcc
CFLAGS  := -mmcu=$(MCU) -B $(DFP)/gcc/dev/$(MCU) -I $(DFP)/include \
           -Os -flto -std=gnu11 -Wall -Wextra -DF_CPU=3333333UL

all: ncb-clock.hex size

speed_table.h: gen_speed_table.py
	python3 gen_speed_table.py

ncb-clock.elf: main.c speed_table.h
	$(CC) $(CFLAGS) main.c -o $@

ncb-clock.hex: ncb-clock.elf
	avr-objcopy -O ihex -R .eeprom $< $@

size: ncb-clock.elf
	avr-size $<

check:
	python3 gen_speed_table.py --check

flash: ncb-clock.hex
	pymcuprog write -t uart -u $(PORT) -d $(MCU) --erase --verify -f $<

fuses:
	pymcuprog write -t uart -u $(PORT) -d $(MCU) -m fuses -o 6 -l 0x00

clean:
	rm -f ncb-clock.elf ncb-clock.hex

.PHONY: all size check flash fuses clean
