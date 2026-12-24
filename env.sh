export PATH="$HOME/.blood/bin:$PATH"
# Blood 0.0.19 emits LLVM 19 syntax for WebAssembly, so Clang 19 or newer is needed.
for v in 21 20 19; do
  if command -v clang-$v >/dev/null && command -v wasm-ld-$v >/dev/null; then
    export BLOOD_CC="$(command -v clang-$v)" BLOOD_WASM_LD="$(command -v wasm-ld-$v)"; break
  fi
done
