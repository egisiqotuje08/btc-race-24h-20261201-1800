# ANALISIS — btc-race-24h-20261201-1800 (Submit ke-2)

## Guardrail persis dari RULES.txt / competition.yaml kit

- Simbol/universe: satu aset `CBBTC` (Coinbase Wrapped BTC, mint
  `cbbtcf3aa214zXHbiAZQwf4122FBYbraNdFqgw4iMij`), melawan USDC, dari pool
  Orca Whirlpool `HxA6SKW5qA4o12fjVgTpXdq2YnZ5Zv1s7SB4FFomsyLM`.
- Modal: "Start: 1,000 USDC (1,000,000,000 quote units...), long only:
  no shorts, no leverage, and cash never goes below 0".
- Posisi: "At most 1 open position, which a buy may take to 100%
  (10,000 bps) of equity"; "At most 16 orders per reply".
- Min notional: "A buy spends at least 1 USDC (1,000,000 quote units),
  and a sell must be worth at least that at the latest close unless it
  empties the position (below_min_notional)".
- Latensi/biaya: order diputuskan pada batch bar t terisi di open bar
  t+1; fee 4 bps per fill, slippage model 2 bps, plus price impact
  constant-product terhadap o_depth bar pengisi. Round trip full-size
  ±26 bps.
- Guardrail race: "An entry meets the bar when, on the race window, it
  made at least 1 trade (its own filled orders; the sale at the end
  does not count) with a maximum drawdown ... of 25% or less."
  (competition.yaml: `min_trades: 1`, `max_drawdown: "0.250000000"`,
  `shorts: false`, `leverage: false`, `min_notional_quote_units:
  "1000000"`, `fee_bps: 4`, `slippage_bps: 2`.)
- Dev gate: "only if its latest grade on the dev window ended with a
  net PnL above 0 USDC after every fee, slippage and price impact
  (the check dev_profitable)"; entry final = submit terakhir sebelum
  deadline (Force_Last) kecuali dipilih manual.
- Jendela: dev = 1.440 bar 1-menit berakhir pada opening
  (1 Des 2026 18:00Z); race = 1.440 bar mulai 15 menit setelah
  deadline (2 Des 2026 18:15Z), di-race live lalu dibekukan dan
  di-grade resmi. "One window decides the ranking: the race window,
  and it alone. The dev window never counts toward the ranking."
- Ranking: net PnL race window tertinggi; seri persis → max drawdown
  lebih kecil → receipt lebih awal. Hadiah $100 untuk 50 tempat
  ($20 juara 1), tanda net PnL tidak menjadi syarat.
- Runtime: `node /bot/main.ts` (Node 22) atau
  `python3 -P -s /bot/main.py` (Python 3.13, PYTHONHASHSEED=0);
  protokol `agent-fun/bars-replay/v1`; dua eksekusi harus menghasilkan
  action log identik byte-for-byte; tanpa network, tanpa wall clock,
  tanpa file di luar /bot.

Catatan koreksi terhadap asumsi awal tugas: guardrail ≥20 trade dan
min notional $100 adalah aturan kompetisi btc-race-4h, BUKAN kompetisi
24h ini (di sini ≥1 trade, min $1). Entry Submit ke-2 tetap dibangun
memenuhi standar internal yang lebih ketat (token $100, ≥20 filled
trades di setiap jendela 1.440 bar) sebagai margin keamanan, tanpa
mengorbankan ekonomi strategi inti.

## Mekanisme skor dev → final

Dev hanya gerbang lulus/gagal (net > 0); skor final murni net PnL pada
data race baru yang belum pernah dilihat siapa pun saat entries close.
Optimum hindsight pada dev window (exact-DP ±+$142 pada pekerjaan
sebelumnya) adalah batas atas lookahead, bukan strategi yang bisa
dieksekusi live: ia mengetahui setiap belokan harga sebelum terjadi.
Karena final adalah data baru, kriteria pemilihan entry bukan skor dev
tertinggi, melainkan keunggulan out-of-sample yang robust: Σ PnL
walk-forward jendela 1.440 bar di luar dev, tetap positif pada fee×2,
jackknife leave-one-window-out, drawdown jauh di bawah 25%, dan
kepatuhan guardrail di setiap jendela.

## Incumbent dan kandidat

- Incumbent Submit ke-1 "Onward Matrix" (commit 6834a7a): dev
  +7,323968 USDC, 6 trades, max DD 0,84%, fee×2 +5,716252, rank dev
  2.066. Mekanisme: EMA45/150 + ret120/240 + vol gate, maks 3 trip.
- Kandidat Submit ke-2: inti t5 `gated_giveback_final` (EMA240 trend
  gate + profit-lock giveback + stop −2%, maks 2 entry) yang di
  harness grader mengalahkan pendahulunya di 1.440 bar (Σ6 +11,47,
  OOS +18,25, fee×2 +4,20, jackknife 6/6; lihat
  ~/workspace/calvin-402-work/t5-btc/REPORT.md), diperbaiki
  kepatuhannya: token round-trip $100 di-clip 10 beli + 10 jual
  (≥20 trade terjamin, biaya token ±$0,08), retry token bila order
  ditolak, filler akhir bila trade <20, sizing entry 100% kas hanya
  pada tren EMA240 terkonfirmasi. Kegagalan struktural t5 di race
  240-bar (keputusan 2 Des 04:34 WIB) tidak berlaku di 1.440 bar:
  gate entry bar 240–1320 dan MIN_HOLD 150 memang dirancang untuk
  horizon 24 jam.
- Gate bukti sebelum commit: walk-forward ≥6 jendela 1.440 bar,
  fee×2 positif, jackknife per jendela, dan menang decisif atas
  incumbent pada harness lokal yang sama (Σ OOS + fee×2 + kepatuhan).
  Angka persisnya di laporan ~/workspace/makefun/btc24h-v2-20261202.md.
