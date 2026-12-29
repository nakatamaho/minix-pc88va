# Linux から i86 版をビルドする

Bash、Python 3、gzip、GNU Make、flock、Linux の C11 コンパイラを使う。配布物を含む minix リポジトリの場所を `MINIX_DIR` で指定できる。既定値は `../../minix`。

```sh
tools/cross/build.sh
tools/cross/smoke.sh
```

`build/cross/image` が MINIX ブートモニタ用の成果物。元の配布ディスク、`build/ref.img`、DOSBox を起動する必要はない。ビルドで使用するファイルは次のとおり。

- Linux ネイティブの `i86-run` は i86 ユーザープログラムの整数命令を実行し、INT 20h で MINIX のメッセージを受けて Linux のファイルやプロセスを操作する。
- i86 版の `cc`、プリプロセッサ、コンパイラ各段、アセンブラ、リンカ、変換ツール、`install`、`installboot` とライブラリはハッシュを照合した I86/USR.gz と I86/USR.TAZ から展開する。コンパイラ本体は当時の ACK バイナリを使用する。
- GNU Make が作業ツリーの Makefile を読み、元のオブジェクト順とスタック指定を使う。生成場所は `build/cross/root/usr/src`。毎回 `include`、`src/kernel`、`src/mm`、`src/fs`、`src/tools` をホストからコピーし直す。作業ディレクトリ内の編集は次のビルドで失われる。
- `JOBS=1` で直列実行、`HOSTCC=clang` でホストコンパイラの変更、`I86_TRACE=1` でツール呼び出しの表示ができる。

この `i86-run` は信頼できる配布版コンパイラ用。パスの置換はセキュリティ境界を提供しない。非同期シグナルの配送、デバイス I/O、カーネルの実行は扱わない。ゲストシステムには [IBM PC 版の HDD 環境](i86-hdd.md)と [VA 版の SASI HDD 環境](sasi.md)がある。VA 版の `make test-sasi` では同じ命令インタプリタを `I86_SYSTEM` 付きでコンパイルし、IPL から MINIX のカーネルとサーバーを実行する。

## バイナリの再現性

```sh
python3 tools/cross/compare.py
python3 tools/cross/compare.py --native-disk build/ref.img
```

最初の検査は、固定した I86/ROOT.gz のファイルシステムを読み、`/minix/1.7.5` と Linux の出力を直接比較する。ブートイメージ内の実行形式も検査する。異なる場合は先頭の差の位置を 16 進数で表示して異常終了する。比較対象の変更は `--image` で指定できる。

2 番目の検査は、セルフビルドを済ませて停止した参照 HDD がある場合に使う。同じソースで作った 67 個のオブジェクト、シンボルを含むリンク済みの kernel、mm、fs、init と完成イメージを比較する。カーネルの移植を始めた後も、この検査は IBM PC 基準版に対して実行する。
