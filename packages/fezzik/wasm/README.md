# fezzik.wasm

WebAssembly: decoding, validation and an interpreter, without host access and without a script language; and, on top, the `WebAssembly` object of scripts
(`js_wasm`, which needs `fezzik.js`).

Core 2.0 with 128-bit vectors, extended constant expressions, tail calls, and exceptions (`try_table` with exnref, and the older `try`/`catch`/`delegate`).

`fezzik.wasm.parser` — `compileModule(data: bytes): Result[WasmModule, WasmProblem {message, offset}]`: decodes, validates fully and compiles to register code.

`fezzik.wasm.module` — `WasmModule`: `imports: list[WasmImport {module, name, descriptor}]`, `exports: list[WasmExport {name, kind, index, descriptor}]`,
`customSection(name): list[bytes]`. `ExternType {kind, params, results, valueType, mutable, min, max}`; the kinds `K_FUNC` … `K_TAG` and types `T_I32` … are in
`fezzik.wasm.ops`.

`fezzik.wasm.store` — `WasmStore(WasmLimits {pages, elements, stack, depth, code, steps})`: what instances share. Things have an address: `WasmExtern {kind, address}`.

- `hostFunction(params, results, f: WasmHostFunction)`, `newMemory(pages, max)`, `newTable(type, min, max, init)`, `newGlobal(value, mutable)`, `newTag(params)`; max -1: none.
- `memory(address): WasmMemory`, `growMemory`, `table(address)`, `growTable`, `globalValue`, `setGlobal`, `describe(extern): ExternType`.
- `setControl(c: StepControl)`: asked for more steps when they are used up; 0 stops the code. Without it code may run for ever.
- `throwing(tag, values): WasmTrap` for a host function that throws; `exceptionTag(t.exception)`, `exceptionValues(t.exception)`; `invoke(extern, args)`.

`fezzik.wasm.instance` — `instantiate(store, module, imports: list[WasmExtern]): Result[WasmInstance, WasmTrap]`, imports in the order of `module.imports`;
`WasmInstance`: `call(name, args): Result[list[WasmValue], WasmTrap]`, `export(name): WasmExtern?`, `exportedMemory(name): WasmMemory?`.

`fezzik.wasm.memory` — `WasmMemory`: `slice(from, to): bytes`, `write(at, data, from, n)`, `load(at, size)`, `store(at, size, v)` (after `touch(end)`), `fill`, `copy`,
`pages()`, `growths`. It is the memory itself: what the host writes the module sees.

`fezzik.wasm.values` — `WasmValue` (`I32`, `I64`, `F32`, `F64`, `V128`, `FuncRef`, `ExternRef`, `ExnRef`), `WasmTrap {kind, message, exception, data}` with `TRAP_…`,
`interface WasmHostFunction {callFromWasm(args)}`, `hostError(message, data)`.

`fezzik.wasm.js_wasm` — `JsWasm(engine: JsEngine, limits: WasmLimits)`, one for an engine, and `install(realm)`: `validate`, `compile`, `instantiate`, `Module`, `Instance`,
`Memory`, `Table`, `Global`, `Tag`, `Exception`, `JSTag`, `CompileError`, `LinkError`, `RuntimeError`.

A host with native Loup functions gives them as `WasmHostFunction`s; no script is needed for that.

## Limits

Some 10 ns for an instruction in a native build (an interpreter: 5 to 50 times slower than an engine that makes machine code). Memory is taken when it is first touched. Nothing of a store is freed before the store itself: code,
memories, and the values that scripts gave as externref.

A script's `memory.buffer` is a copy in the script's heap, brought up to date at each call between script and module. That is right for one thread, but costs time in
proportion to the memory that is in use.

A signalling NaN in an f32 becomes a quiet one when it passes through `WasmValue.F32`, as argument, result or global; inside of modules it keeps its bits.

## Not yet

Garbage-collected types and typed function references; 64-bit and multiple memories; threads and shared memory; relaxed vector instructions; `compileStreaming` and
`instantiateStreaming`; `WebAssembly.Suspending`; machine code.

## Sources

The WebAssembly core specification 2.0 with the tail call, exception handling and extended constant expression proposals, and its JavaScript interface.
The files with a header are ported in part from Ladybird's LibWasm (BSD-2-Clause).
