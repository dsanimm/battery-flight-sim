//! Independent continuous discharge and rotor calculations for the heavy SA88 duty.
//! Only the empirical tables and physical parameters are shared with the NumPy model.
use std::slice;
const PAIR: usize = 9;
type State = [f64; 9]; // two SOCs, average RC pair, weak RC pair, three cell temperatures

fn locate(grid: &[f64], point: f64) -> (usize, f64) {
    let i = grid
        .partition_point(|v| *v <= point)
        .saturating_sub(1)
        .min(grid.len() - 2);
    (
        i,
        ((point - grid[i]) / (grid[i + 1] - grid[i])).clamp(0.0, 1.0),
    )
}

struct Cell<'a> {
    temp: &'a [f64],
    soc: &'a [f64],
    map: &'a [f64],
    p: &'a [f64],
}

impl Cell<'_> {
    #[inline]
    fn properties(&self, soc: f64, j: usize, b: f64) -> [f64; PAIR] {
        let (i, a) = locate(self.soc, soc);
        let n = self.soc.len() * PAIR;
        let m = &self.map[j * n + i * PAIR..];
        std::array::from_fn(|k| {
            let lo = m[k] + a * (m[k + PAIR] - m[k]);
            let hi = m[n + k] + a * (m[n + PAIR + k] - m[n + k]);
            lo + b * (hi - lo)
        })
    }

    // Checks are in physical units. The smaller current root avoids subtractive cancellation.
    fn field(&self, y: &State, watts: f64, r: f64, reserve: f64) -> Result<(State, f64), i32> {
        let p = self.p;
        let mid = (y[6] + y[7] + y[8]) / 3.0;
        let (j, b) = locate(self.temp, mid);
        let a = self.properties(y[0], j, b);
        let w = self.properties(y[1], j, b);
        let voc = a[1] - y[2] - y[3];
        let disc = voc * voc - 4.0 * watts * (a[2] * r + p[0]);
        if disc < 0.0 {
            return Err(1);
        }
        let v = 0.5 * (voc + disc.sqrt());
        let amps = watts / v;
        let rw = r * p[2];
        let weak = w[1] - y[4] - y[5] - amps * rw * w[2];
        if !(weak >= 2.5 && v >= p[7]) {
            return Err(1);
        }
        if amps > 102.0 {
            return Err(2);
        }
        if y[6].max(y[7]).max(y[8]) > 60.0 {
            return Err(3);
        }
        if y[1] < reserve {
            return Err(4);
        }
        let heat = amps * (0.5 * (w[0] + w[1]) - weak - (mid + 273.15) * w[8]) / 3.0;
        let mut dy = [0.0; 9];
        dy[0] = -amps / p[1];
        dy[1] = dy[0] / p[3];
        for k in 0..2 {
            let l = 3 + 2 * k;
            dy[2 + k] = (amps * r * a[l] - y[2 + k]) / (a[l] * a[l + 1]);
            dy[4 + k] = (amps * rw * w[l] - y[4 + k]) / (w[l] * w[l + 1]);
        }
        for i in 6..9 {
            let mut q = heat + p[4] * (p[5] - y[i]);
            if i == 6 {
                q += p[8] * amps * amps
            } else {
                q += p[9] * (y[i - 1] - y[i])
            }
            if i < 8 {
                q += p[9] * (y[i + 1] - y[i])
            }
            dy[i] = q / p[6];
        }
        Ok((dy, v))
    }

    fn step(&self, y: &mut State, dt: f64, w: f64, r: f64, s: f64) -> Result<(), i32> {
        let (f, _) = self.field(y, w, r, s)?;
        let mid = std::array::from_fn(|k| y[k] + dt * 0.5 * f[k]);
        let (g, _) = self.field(&mid, w, r, s)?;
        for k in 0..9 {
            y[k] += dt * g[k]
        }
        Ok(())
    }

    fn ending(&self, mut y: State, dt: f64, r: f64) -> Result<f64, i32> {
        let p = self.p;
        let segments = if p[17] > 0.5 {
            [(15, p[14], 0.05), (180, p[15], 0.05), (105, p[16], 0.05)]
        } else {
            [(105, p[16], 0.20), (60, p[14], 0.05), (105, p[16], 0.05)]
        };
        let mut last = 0.0;
        for (sec, power, reserve) in segments {
            for _ in 0..(sec as f64 / dt).round() as usize {
                self.step(&mut y, dt, power, r, reserve)?
            }
            // Check each terminal instant under its original load *before* switching.
            last = self.field(&y, power, r, reserve)?.1;
        }
        Ok(last)
    }
}

/// p: wire, capacity C, weak R and Q multipliers, node UA, air C, node C,
/// floor, contact resistance, axial conductance, takeoff/steady resistance scales,
/// cell W for takeoff, cruise, failure hover, divert, approach, failure flag.
/// mode=1 is the cheaper monotone late-branch search for development only.
/// mode=0 visits every ending, including in takeoff, until the first rejection.
#[no_mangle]
pub unsafe extern "C" fn flight(
    nt: usize,
    ns: usize,
    data: *const f64,
    parameters: *const f64,
    dt: f64,
    spacing: f64,
    mode: i32,
    output: *mut f64,
) {
    let data = slice::from_raw_parts(data, nt + ns + nt * ns * PAIR);
    let p = slice::from_raw_parts(parameters, 18);
    let out = slice::from_raw_parts_mut(output, 5);
    let cell = Cell {
        temp: &data[..nt],
        soc: &data[nt..nt + ns],
        map: &data[nt + ns..],
        p,
    };
    let mut y = [1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 25.0, 25.0, 25.0];
    let take = (75.0 / dt).round() as usize;
    let interval = (spacing / dt).round() as usize;
    let start = if p[17] > 0.5 { 0 } else { take };
    let mut marks = Vec::new();
    let mut limit = 0;
    let mut stop = 0;
    for i in 0..(7200.0 / dt) as usize {
        if i >= start && (i - start) % interval == 0 {
            marks.push(y)
        }
        let k = if i < take { 0 } else { 1 };
        if let Err(code) = cell.step(
            &mut y,
            dt,
            p[12 + k],
            p[10 + k],
            if p[17] > 0.5 { 0.05 } else { 0.20 },
        ) {
            limit = code;
            stop = i;
            break;
        }
    }
    if limit == 0 {
        out[0] = -999.0;
        return;
    }
    let mut tries = 0;
    let mut test = |idx: usize| {
        tries += 1;
        let r = if start + idx * interval < take {
            p[10]
        } else {
            p[11]
        };
        cell.ending(marks[idx], dt, r)
    };
    let mut first = marks.len();
    if mode == 1 {
        let mut lo = 0;
        while lo < first {
            let j = (lo + first) / 2;
            match test(j) {
                Ok(_) => lo = j + 1,
                Err(code) => {
                    first = j;
                    limit = code;
                }
            }
        }
    } else {
        for j in 0..first {
            if let Err(code) = test(j) {
                first = j;
                limit = code;
                break;
            }
        }
    }
    let t = (start + first * interval) as f64 * dt;
    let last = if first > 0 {
        test(first - 1).unwrap_or(f64::NAN)
    } else {
        0.0
    };
    out[0] = t - 75.0; // first rejected plan = fork time + 105 s landing - 180 s hold
    out[1] = limit as f64;
    out[2] = last;
    out[3] = tries as f64;
    out[4] = stop as f64 * dt;
}

// Rotor screen. The section data are serialized as a sequence of
// [Re, N, largest pre-stall angle, alpha[N], lift[N], drag[N]] records.
use std::f64::consts::PI;
struct Curve<'a> {
    re: f64,
    high: f64,
    alpha: &'a [f64],
    cl: &'a [f64],
    cd: &'a [f64],
}

impl Curve<'_> {
    #[inline]
    fn at(&self, alpha: f64) -> (f64, f64, bool) {
        let (j, t) = locate(self.alpha, alpha);
        (
            self.cl[j] + t * (self.cl[j + 1] - self.cl[j]),
            self.cd[j] + t * (self.cd[j + 1] - self.cd[j]),
            alpha >= self.alpha[0] && alpha <= self.high,
        )
    }
}

#[inline]
fn airfoil(p: &[Curve], re: f64, alpha: f64) -> (f64, f64, bool) {
    let k = p.partition_point(|c| c.re < re).clamp(1, p.len() - 1);
    let a = &p[k - 1];
    let b = &p[k];
    let s = ((re - a.re) / (b.re - a.re)).clamp(0., 1.);
    let (l1, d1, i1) = a.at(alpha);
    let (l2, d2, i2) = b.at(alpha);
    (
        l1 + s * (l2 - l1),
        d1 + s * (d2 - d1),
        re >= p[0].re && re <= p[p.len() - 1].re && (i1 || s == 1.) && (i2 || s == 0.),
    )
}

type Observation = [f64; 10];
// thrust, shaft work, profile work, uncovered count fraction, max residual,
// tip, blade pitch at 75% span, outside-work fraction, bad roots, least local Re.
struct Rotor<'a> {
    p: &'a [Curve<'a>],
    n: usize,
    rho: f64,
    target: f64,
    radius: f64,
    axial: f64,
    inplane: f64,
    chord: f64,
    twist: f64,
    taper: f64,
    bend: f64,
    sweep: f64,
    cn: f64,
    cd: f64,
}

impl Rotor<'_> {
    fn section(&self, r: f64, pitch: f64) -> (f64, f64) {
        let t = 0.75 - r;
        let z = 0.625 - r;
        (
            self.chord * (1. + self.taper * z + self.sweep * (z * z - 0.046875)),
            pitch + t * (self.twist + self.bend * t),
        )
    }

    fn hover(&self, tip: f64, pitch: f64) -> Observation {
        let mut out = [0.; 10];
        out[5] = tip;
        out[6] = pitch;
        out[9] = 1.0e9;
        let dr = 0.75 / self.n as f64;
        let vi = self.axial;
        let a0 = 0.5
            * (vi + (vi * vi + 2. * self.target / (self.rho * PI * self.radius.powi(2))).sqrt());
        for i in 0..self.n {
            let r = 0.25 + dr * (i as f64 + 0.5);
            let (ch, angle) = self.section(r, pitch);
            let loading = 3. * ch / (8. * PI * r * self.radius);
            let u = tip * r;
            let res = |va: f64, vt: f64| {
                let t = u - vt;
                let w2 = va * va + t * t;
                let w = w2.sqrt();
                let s = va / w;
                let c = t / w;
                let re = self.rho * ch * w / 1.90e-5;
                let (cl, cd, inside) = airfoil(self.p, re, angle - va.atan2(t).to_degrees());
                let cn = cl * c - cd * s;
                let ct = cl * s + cd * c;
                let f = 4. / (PI * PI)
                    * (-1.5 * (1. - r) / (r * s)).exp().acos()
                    * (-6. * (r - 0.25) / s).exp().acos();
                (
                    loading * w2 * cn - f * va * (va - vi),
                    loading * w2 * ct - f * va * vt,
                    cn,
                    ct,
                    cd,
                    re,
                    inside,
                )
            };
            let mut a = a0
                .min(u * ((angle + 4.).to_radians()).tan())
                .max(vi + 1.0e-5);
            let mut b = 0.02 * u;
            for _ in 0..28 {
                let (f, g, ..) = res(a, b);
                let err = f * f + g * g;
                if err < 1.0e-18 {
                    break;
                }
                let h = 1.0e-5;
                let (fa, ga, ..) = res(a + h, b);
                let (fb, gb, ..) = res(a, b + h);
                let (j, k, l, m) = ((fa - f) / h, (fb - f) / h, (ga - g) / h, (gb - g) / h);
                let det = j * m - k * l;
                if det.abs() < 1.0e-16 {
                    break;
                }
                let da = (k * g - m * f) / det;
                let db = (l * f - j * g) / det;
                let mut t = 1.;
                let mut accepted = false;
                for _ in 0..15 {
                    let (x, y) = (a + t * da, b + t * db);
                    if x > vi && y > 0. && y < u {
                        let (f1, g1, ..) = res(x, y);
                        if f1 * f1 + g1 * g1 < err {
                            a = x;
                            b = y;
                            accepted = true;
                            break;
                        }
                    }
                    t *= 0.5;
                }
                if !accepted {
                    break;
                }
            }
            let (f, g, cn, ct, cd, re, ok) = res(a, b);
            let w2 = (u - b) * (u - b) + a * a;
            let scale = 1.5 * self.rho * ch * self.radius * dr * w2;
            let err = (f * f + g * g).sqrt();
            out[0] += scale * cn;
            out[1] += scale * ct * u;
            out[2] += scale * cd * w2.sqrt();
            if !ok {
                out[3] += 1. / self.n as f64
            }
            out[4] = out[4].max(err);
            out[9] = out[9].min(re);
            if !(err < 1.0e-7 && cn > 0. && b > 0. && b < u && a > vi) {
                out[8] += 1.
            }
        }
        out
    }

    fn moving(&self, tip: f64, pitch: f64, az: &[f64]) -> Observation {
        let mut out = [0.; 10];
        out[5] = tip;
        out[6] = pitch;
        out[9] = 1.0e9;
        let dr = 0.75 / self.n as f64;
        let mut weight = 0.;
        let v = self.axial;
        for i in 0..self.n {
            let r = 0.25 + dr * (i as f64 + 0.5);
            let (ch, angle) = self.section(r, pitch);
            let scale = 1.5 * self.rho * ch * self.radius * dr / az.len() as f64;
            for z in az {
                let u = tip * r + self.inplane * z;
                let w2 = u * u + v * v;
                let w = w2.sqrt();
                let re = self.rho * w * ch / 1.90e-5;
                let (cl, cd, ok) = airfoil(self.p, re, angle - v.atan2(u).to_degrees());
                let f = scale * w2;
                let dw = f * w;
                weight += dw;
                if ok && u > 0. {
                    out[0] += f * (cl * u - cd * v) / w;
                    out[2] += dw * cd;
                } else {
                    out[0] += f * self.cn;
                    out[2] += dw * self.cd;
                    out[3] += 1.;
                    out[7] += dw;
                }
                out[9] = out[9].min(re);
            }
        }
        out[3] /= (az.len() * self.n) as f64;
        out[7] /= weight;
        out
    }

    fn run(&self, mode: i32, tip: f64, pitch: f64) -> Observation {
        if mode == 0 {
            return self.hover(tip, pitch);
        }
        if mode == 1 || mode == 2 {
            let isolated = mode == 1;
            let mut pair = if isolated {
                (-2., 20.)
            } else {
                (0.8 * tip, 1.25 * tip)
            };
            let eval = |v| {
                if isolated {
                    self.hover(tip, v)
                } else {
                    self.hover(v, pitch)
                }
            };
            // Guard regula falsi by periodic bisection. Intermediate states
            // outside the polars are never returned as validated solutions.
            let mut left = eval(pair.0)[0] - self.target;
            let mut right = eval(pair.1)[0] - self.target;
            for j in 0..26 {
                let t = if j % 5 == 4 || left >= 0. || right <= 0. {
                    0.5
                } else {
                    (-left / (right - left)).clamp(0.02, 0.98)
                };
                let u = pair.0 + (pair.1 - pair.0) * t;
                let obs = eval(u);
                let val = obs[0] - self.target;
                if val.abs() < 1.0e-6 {
                    return obs;
                }
                if val > 0. {
                    pair.1 = u;
                    right = val;
                } else {
                    pair.0 = u;
                    left = val;
                }
            }
            return eval(pair.1);
        }
        // Pair azimuths with identical sine, including the sign reversal.
        let az: Vec<f64> = (0..self.n / 2)
            .flat_map(|i| {
                let s = (PI * (i as f64 + 0.5) / self.n as f64).sin();
                [s, -s]
            })
            .collect();
        if mode == 3 {
            return self.moving(tip, pitch, &az);
        }
        let mut lo = 0.62;
        let mut hi = lo;
        let mut have = false;
        for j in 0..23 {
            hi = 0.65 + (1.5f64.sqrt() - 0.65) * j as f64 / 22.;
            let yp = self.moving(tip * hi, pitch, &az)[0];
            if yp >= self.target {
                have = true;
                break;
            }
            lo = hi;
        }
        if have {
            for _ in 0..if mode == 4 { 17 } else { 9 } {
                let x = 0.5 * (lo + hi);
                if self.moving(tip * x, pitch, &az)[0] >= self.target {
                    hi = x
                } else {
                    lo = x
                }
            }
        }
        let mut ans = self.moving(tip * hi, pitch, &az);
        if !have {
            ans[8] = 1.
        }
        ans
    }
}

/// modes: 0 evaluate hover, 1 isolated trim by pitch, 2 installed trim
/// by RPM, 3 forward evaluation, 4 forward trim, 5 coarse forward trim.
#[no_mangle]
pub unsafe extern "C" fn rotor(
    count: usize,
    size: usize,
    data: *const f64,
    mode: i32,
    n: usize,
    rows: *const f64,
    result: *mut f64,
) {
    let mut data = slice::from_raw_parts(data, size);
    let mut curves = Vec::new();
    while data.len() >= 3 {
        let m = data[1] as usize;
        if m < 2 || 3 + m * 3 > data.len() {
            return;
        }
        curves.push(Curve {
            re: data[0],
            high: data[2],
            alpha: &data[3..3 + m],
            cl: &data[3 + m..3 + 2 * m],
            cd: &data[3 + 2 * m..3 + 3 * m],
        });
        data = &data[3 + 3 * m..];
    }
    if curves.len() < 2 || n < 2 || n % 2 != 0 {
        return;
    }
    let spec = slice::from_raw_parts(rows, 14 * count);
    let dest = slice::from_raw_parts_mut(result, 10 * count);
    for (z, out) in spec.chunks_exact(14).zip(dest.chunks_exact_mut(10)) {
        let machine = Rotor {
            p: &curves,
            n,
            rho: z[0],
            target: z[1],
            radius: z[2],
            axial: z[3],
            inplane: z[4],
            chord: z[5],
            twist: z[6],
            taper: z[7],
            bend: z[8],
            sweep: z[9],
            cn: z[10],
            cd: z[11],
        };
        out.copy_from_slice(&machine.run(mode, z[12], z[13]));
    }
}
