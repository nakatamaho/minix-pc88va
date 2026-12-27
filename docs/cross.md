# Linux から i86 版をビルドする

Bash、Python 3、gzip、GNU Make、flock、Linux の C11 コンパイラを使う。配布物を含む minix リポジトリの場所を `MINIX_DIR` で指定できる。既定値は `../minix`。

```sh
tools/cross/build.sh
tools/cross/smoke.sh
```

`build/cross/image` が MINIX ブートモニタ用の成果物。元の配布ディスク、`build/ref.img`、DOSBox を起動する必要はない。ビルドで使用するファイルは次のとおり。

- Linux ネイティブの `i86-run` は i86 ユーザープログラムの整数命令を実行し、INT 20h で MINIX のメッセージを受けて Linux のファイルやプロセスを操作する。
- i86 版の `cc`、プリプロセッサ、コンパイラ各段、アセンブラ、リンカ、変換ツール、`install`、`installboot` とライブラリはハッシュを照合した I86/USR.gz と I86/USR.TAZ から展開する。コンパイラ本体は当時の ACK バイナリを使用する。
- GNU Make が作業ツリーの Makefile を読み、元のオブジェクト順とスタック指定を使う。生成場所は `build/cross/root/usr/src`。毎回 `include`、`src/kernel`、`src/mm`、`src/fs`、`src/tools` をホストからコピーし直す。作業ディレクトリ内の編集は次のビルドで失われる。
- `JOBS=1` で直列実行、`HOSTCC=clang` でホストコンパイラの変更、`I86_TRACE=1` でツール呼び出しの表示ができる。

実行ツールは信頼できる配布版コンパイラ用。パスの置換はセキュリティ境界を提供しない。汎用の MINIX 実行環境には対応しない。例えば非同期シグナルの配送、デバイス I/O、カーネルの実行は扱わない。ゲストシステムの実行には [HDD 環境](i86-hdd.md) を使う。
