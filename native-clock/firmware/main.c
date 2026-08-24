/* main.c -- the native clock block's speed controller (U20, ATtiny1626 VQFN-20)
 *
 * Implements PROPOSAL-native-clock-block.md sections 3 and 5 exactly:
 *
 *   BOOT   Hold /~RESET (PB2, open-drain) from MCU power-on. Bring the Si5351A
 *          up per the study's sequence -- outputs off FIRST, so the 25 MHz
 *          power-on-default hazard becomes a driven-low CK1 while the console
 *          is already in reset. Program PLLA + MS0 for 1x, one PLL reset
 *          (register 177, the ONLY time it is ever written), enable CLK0, wait
 *          for lock, release the console. On any failure: keep holding reset
 *          and blink a fault code forever ("hold and blink" -- releasing into
 *          a bad clock is not a graceful degradation).
 *
 *   ARM    /CPU/LRST (PA4) is MouseBiteLabs' L+R+Start decode, active LOW,
 *          and it is NEVER a trigger: it is low ~20 ms at every power-on
 *          because the button nets boot unbiased. The rule, verbatim from the
 *          study: edge-trigger on the qualifier, gated by LRST already low,
 *          and only after /~RESET has been released AND LRST has read HIGH
 *          continuously for >= 50 ms since that release.
 *
 *   STEP   While armed: Right (PA5) = next speed up, Left (PA6) = next speed
 *          down, Down (PA7) = return to 1x. A change rewrites MS0 registers
 *          42..49 in one auto-incrementing burst (latches on the last byte,
 *          ~1.4 us transition); register 16's MS0_INT bit is corrected first
 *          when crossing between integer and fractional rows. Register 177 is
 *          never touched again.
 *
 *   LED    PB3 through R84. Speed acknowledge: (index+1) short blinks.
 *          Fault: endless groups of N blinks -- 2 = SYS_INIT timeout,
 *          3 = I2C failure, 4 = PLL never locked.
 *
 *   SHOW   PC0 drives Q11's gate, an open-drain shunt on the CONSOLE's green
 *          power LED (Division 6 convention): solid at stock, strobing
 *          slower the deeper the underclock, faster the higher the overclock
 *          -- STROBE_HALF in speed_table.h, asserted at generation. PC0 HIGH
 *          BLANKS the LED (the FET diverts R25's current); low or released
 *          is the stock circuit, so an unprogrammed or faulted MCU shows a
 *          normal power LED. The red low-battery LED is on its own branch:
 *          hardware blanks the green before red lights, so the battery
 *          warning always outranks the strobe.
 *
 *   LOCK   PC1 reads JP6 (internal pull-up, strap to GND). Fitted = low =
 *          locked: every qualifier is ignored and the block stays at 1x --
 *          a plain crystal replacement until the strap is removed. Read
 *          live, each tick; the jumper is expected to change only between
 *          power-ups.
 *
 * Clock: internal 20 MHz oscillator / 6 (factory default) = 3.333 MHz.
 * Fuses: SYSCFG1.SUT must be programmed to 0 (see FLASHING.md); SYSCFG0 is
 * never touched, so PA0 stays UPDI and the board reflashes forever.
 */

#define F_CPU 3333333UL

#include <avr/io.h>
#include <util/delay.h>
#include <stdint.h>

#include "speed_table.h"

/* ---------------------------------------------------------------- pins ---- */
/* PB2 -> /~{RESET}: OPEN-DRAIN ONLY. Drive low = output 0; release = input.
 * Never drive high -- U5's PG and R29's pull-up own the high state.          */
static inline void reset_hold(void)    { PORTB.OUTCLR = PIN2_bm; PORTB.DIRSET = PIN2_bm; }
static inline void reset_release(void) { PORTB.DIRCLR = PIN2_bm; }

static inline void led(uint8_t on) { if (on) PORTB.OUTSET = PIN3_bm; else PORTB.OUTCLR = PIN3_bm; }

/* PC0 -> Q11 gate (console-LED shunt): HIGH blanks the console's green LED.
 * PC1 <- JP6 (lock strap): LOW = locked. R85 holds the gate low whenever PC0
 * is not driving, so every fault/reset path degrades to the stock LED.       */
static inline void show_stock(void) { PORTC.OUTCLR = PIN0_bm; }
static inline uint8_t lock_fitted(void) { return !(PORTC.IN & PIN1_bm); }

/* ---------------------------------------------------------------- TWI ---- */
/* 100 kHz from 3.333 MHz: fSCL = fCLK/(10 + 2*MBAUD) -> MBAUD 11 = 104 kHz. */
#define SI5351_ADDR 0x60

static void twi_init(void)
{
    TWI0.MBAUD = 11;
    TWI0.MCTRLA = TWI_ENABLE_bm;
    TWI0.MSTATUS = TWI_BUSSTATE_IDLE_gc;
}

static uint8_t twi_wait(void)
{
    uint16_t t = 60000;                       /* ~ms-scale guard at 3.3 MHz  */
    while (!(TWI0.MSTATUS & (TWI_WIF_bm | TWI_RIF_bm)))
        if (--t == 0) return 1;
    if (TWI0.MSTATUS & (TWI_ARBLOST_bm | TWI_BUSERR_bm)) return 1;
    return 0;
}

/* write buf[0..n) to registers starting at reg (Si5351 auto-increments) */
static uint8_t si_write(uint8_t reg, const uint8_t *buf, uint8_t n)
{
    TWI0.MADDR = (SI5351_ADDR << 1);
    if (twi_wait() || (TWI0.MSTATUS & TWI_RXACK_bm)) goto fail;
    TWI0.MDATA = reg;
    if (twi_wait() || (TWI0.MSTATUS & TWI_RXACK_bm)) goto fail;
    while (n--) {
        TWI0.MDATA = *buf++;
        if (twi_wait() || (TWI0.MSTATUS & TWI_RXACK_bm)) goto fail;
    }
    TWI0.MCTRLB = TWI_MCMD_STOP_gc;
    return 0;
fail:
    TWI0.MCTRLB = TWI_MCMD_STOP_gc;
    return 1;
}

static uint8_t si_write1(uint8_t reg, uint8_t val) { return si_write(reg, &val, 1); }

static uint8_t si_read1(uint8_t reg, uint8_t *out)
{
    TWI0.MADDR = (SI5351_ADDR << 1);
    if (twi_wait() || (TWI0.MSTATUS & TWI_RXACK_bm)) goto fail;
    TWI0.MDATA = reg;
    if (twi_wait() || (TWI0.MSTATUS & TWI_RXACK_bm)) goto fail;
    TWI0.MADDR = (SI5351_ADDR << 1) | 1;      /* repeated start, read */
    if (twi_wait()) goto fail;
    *out = TWI0.MDATA;
    TWI0.MCTRLB = TWI_ACKACT_NACK_gc | TWI_MCMD_STOP_gc;
    return 0;
fail:
    TWI0.MCTRLB = TWI_MCMD_STOP_gc;
    return 1;
}

/* ---------------------------------------------------------------- LED ---- */
static void blink(uint8_t n, uint16_t on_ms, uint16_t off_ms)
{
    while (n--) {
        led(1);
        for (uint16_t i = 0; i < on_ms; i++) _delay_ms(1);
        led(0);
        for (uint16_t i = 0; i < off_ms; i++) _delay_ms(1);
    }
}

/* Hold the console in reset forever and explain ourselves. Deliberate: the
 * study weighs this against releasing into a possibly-25 MHz CK1 and chooses
 * the dead-looking console that at least says why.                           */
static void fault(uint8_t code) __attribute__((noreturn));
static void fault(uint8_t code)
{
    reset_hold();
    PORTC.DIRCLR = PIN0_bm;           /* release the shunt: console LED stock */
    for (;;) { blink(code, 180, 220); _delay_ms(1200); }
}
#define FAULT_SYSINIT 2
#define FAULT_I2C     3
#define FAULT_LOL     4

/* ------------------------------------------------------------- Si5351 ---- */
#define REG_STATUS      0
#define REG_OEB         3
#define REG_PLL_SRC     15
#define REG_CLK0_CTRL   16
#define REG_PLLA        26
#define REG_MS0         42
#define REG_PLL_RESET   177
#define REG_XTAL_CL     183

#define SYS_INIT_bm  0x80
#define LOL_A_bm     0x20

/* CLK0_CTRL: PDN=0, MS0_INT per row, MS0_SRC=PLLA, no invert,
 * CLK0_SRC=MultiSynth (11), IDRV=8 mA (11).                                  */
static inline uint8_t clk0_ctrl(uint8_t integer) { return integer ? 0x4F : 0x0F; }

static uint8_t cur_idx = SPEED_IDX_1X;
static uint8_t cur_int = 1;
static uint16_t strobe_cnt = 0;

static void apply_speed(uint8_t idx)
{
    const speed_t *s = &SPEEDS[idx];
    if (s->integer != cur_int) {
        if (si_write1(REG_CLK0_CTRL, clk0_ctrl(s->integer))) fault(FAULT_I2C);
        cur_int = s->integer;
    }
    if (si_write(REG_MS0, s->ms, 8)) fault(FAULT_I2C);   /* latches on last byte */
    cur_idx = idx;
    strobe_cnt = 0;                   /* new pattern starts in the lit phase   */
    show_stock();
}

static void si5351_boot(void)
{
    uint8_t st;
    uint16_t t;

    /* SYS_INIT clear, with timeout (~250 ms of tries) */
    for (t = 0; ; t++) {
        if (t >= 2500) fault(FAULT_SYSINIT);
        if (!si_read1(REG_STATUS, &st) && !(st & SYS_INIT_bm)) break;
        _delay_us(100);
    }

    static const uint8_t all_off[] = {0xFF};
    if (si_write(REG_OEB, all_off, 1)) fault(FAULT_I2C);  /* first transaction:
        outputs disabled -- reg 24 default drives CK1 LOW, not 25 MHz         */
    if (si_write1(REG_XTAL_CL, 0x92)) fault(FAULT_I2C);   /* CL = 8 pF        */
    if (si_write1(REG_PLL_SRC, 0x00)) fault(FAULT_I2C);   /* both PLLs: XTAL  */
    if (si_write(REG_PLLA, PLLA_REGS, 8)) fault(FAULT_I2C);
    if (si_write(REG_MS0, SPEEDS[SPEED_IDX_1X].ms, 8)) fault(FAULT_I2C);
    if (si_write1(REG_CLK0_CTRL, clk0_ctrl(1))) fault(FAULT_I2C);
    for (uint8_t r = 17; r <= 23; r++)                    /* CLK1..7 powered  */
        if (si_write1(r, 0x80)) fault(FAULT_I2C);         /* down             */
    if (si_write1(REG_PLL_RESET, 0xAC)) fault(FAULT_I2C); /* ONLY write ever  */
    if (si_write1(REG_OEB, 0xFE)) fault(FAULT_I2C);       /* CLK0 on          */

    for (t = 0; ; t++) {                                  /* wait for lock    */
        if (t >= 2500) fault(FAULT_LOL);
        if (!si_read1(REG_STATUS, &st) && !(st & LOL_A_bm)) break;
        _delay_us(100);
    }
    cur_idx = SPEED_IDX_1X;
    cur_int = 1;
}

/* ------------------------------------------------------------ buttons ---- */
/* 2 ms tick, 3-sample majority per input. Bit set = electrically LOW (active). */
typedef struct { uint8_t hist; uint8_t low; } deb_t;

static void deb_feed(deb_t *d, uint8_t raw_high)
{
    d->hist = (uint8_t)((d->hist << 1) | (raw_high ? 1 : 0)) & 0x07;
    if (d->hist == 0x07) d->low = 0;
    else if (d->hist == 0x00) d->low = 1;
}

int main(void)
{
    reset_hold();                     /* before anything else, per the study  */

    PORTB.DIRSET = PIN3_bm;           /* LED */
    led(0);

    /* Inputs. LRST has R82 externally; the button nets get the internal
     * pull-up as well -- they are shared with the CPU's own (weak, sometimes
     * unbiased) pulls, and a second pull-up only firms the idle level.       */
    PORTA.PIN4CTRL = PORT_PULLUPEN_bm;
    PORTA.PIN5CTRL = PORT_PULLUPEN_bm;
    PORTA.PIN6CTRL = PORT_PULLUPEN_bm;
    PORTA.PIN7CTRL = PORT_PULLUPEN_bm;

    /* The lock strap: JP6 shorts PC1 to GND when fitted; open reads high.    */
    PORTC.PIN1CTRL = PORT_PULLUPEN_bm;

    /* Unused pins: input buffers off so nothing floats and sips. */
    PORTA.PIN1CTRL = PORT_ISC_INPUT_DISABLE_gc;
    PORTA.PIN2CTRL = PORT_ISC_INPUT_DISABLE_gc;
    PORTA.PIN3CTRL = PORT_ISC_INPUT_DISABLE_gc;
    PORTB.PIN4CTRL = PORT_ISC_INPUT_DISABLE_gc;
    PORTB.PIN5CTRL = PORT_ISC_INPUT_DISABLE_gc;
    PORTC.PIN2CTRL = PORT_ISC_INPUT_DISABLE_gc;
    PORTC.PIN3CTRL = PORT_ISC_INPUT_DISABLE_gc;

    twi_init();
    si5351_boot();

    reset_release();                  /* clock proven; the console may boot   */
    show_stock();                     /* take the shunt line only once the    */
    PORTC.DIRSET = PIN0_bm;           /* clock is good; it drives low = stock */
    blink(1, 60, 0);                  /* one blip: alive, running 1x          */

    deb_t lrst = {0x07, 0}, btn_r = {0x07, 0}, btn_l = {0x07, 0}, btn_d = {0x07, 0};
    uint8_t r_was = 0, l_was = 0, d_was = 0;
    uint8_t armed_ok = 0;             /* LRST seen high >= 50 ms post-release */
    uint8_t high_ticks = 0;

    for (;;) {
        _delay_ms(2);
        uint8_t in = PORTA.IN;
        deb_feed(&lrst,  in & PIN4_bm);
        deb_feed(&btn_r, in & PIN5_bm);
        deb_feed(&btn_l, in & PIN6_bm);
        deb_feed(&btn_d, in & PIN7_bm);

        if (!armed_ok) {              /* the study's 50 ms continuous-high gate */
            if (!lrst.low) { if (high_ticks < 25) high_ticks++; else armed_ok = 1; }
            else high_ticks = 0;
            r_was = btn_r.low; l_was = btn_l.low; d_was = btn_d.low;
            continue;
        }

        /* L+R+Start held right now, and no lock strap: JP6 fitted means every
         * qualifier is ignored and the block stays wherever it booted -- 1x. */
        uint8_t armed = lrst.low && !lock_fitted();

        /* falling edges on the qualifiers, gated by armed */
        if (armed && btn_r.low && !r_was && cur_idx + 1 < SPEED_COUNT) {
            apply_speed(cur_idx + 1);
            blink(cur_idx + 1, 70, 130);
        }
        if (armed && btn_l.low && !l_was && cur_idx > 0) {
            apply_speed(cur_idx - 1);
            blink(cur_idx + 1, 70, 130);
        }
        if (armed && btn_d.low && !d_was && cur_idx != SPEED_IDX_1X) {
            apply_speed(SPEED_IDX_1X);
            blink(SPEED_IDX_1X + 1, 70, 130);
        }
        r_was = btn_r.low; l_was = btn_l.low; d_was = btn_d.low;

        /* The console's own LED: Division 6 style. STROBE_HALF is in 2 ms
         * ticks of THIS loop (the ack blinks above stall it briefly, which
         * reads as "confirmed" before the new pattern starts lit).           */
        uint16_t half = STROBE_HALF[cur_idx];
        if (half == 0) {
            show_stock();             /* stock speed: solid, hardware's own   */
            strobe_cnt = 0;
        } else if (++strobe_cnt >= half) {
            strobe_cnt = 0;
            PORTC.OUTTGL = PIN0_bm;
        }
    }
}
