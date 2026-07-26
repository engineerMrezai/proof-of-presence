#!/usr/bin/env bash
# Compiles the circuit and runs the Groth16 trusted setup. Needs circom on PATH.
set -e
cd "$(dirname "$0")"
SNARKJS="node node_modules/snarkjs/build/cli.cjs"
mkdir -p build

echo "[1/6] compile circuit"
circom circuit.circom --r1cs --wasm --sym -l node_modules -o build

echo "[2/6] powers of tau (new)"
$SNARKJS powersoftau new bn128 12 build/pot12_0000.ptau -v

echo "[3/6] powers of tau (contribute + prepare)"
$SNARKJS powersoftau contribute build/pot12_0000.ptau build/pot12_0001.ptau --name="pop" -v -e="pop entropy"
$SNARKJS powersoftau prepare phase2 build/pot12_0001.ptau build/pot12_final.ptau -v

echo "[4/6] groth16 setup"
$SNARKJS groth16 setup build/circuit.r1cs build/pot12_final.ptau build/circuit_0000.zkey

echo "[5/6] contribute to zkey"
$SNARKJS zkey contribute build/circuit_0000.zkey build/circuit_final.zkey --name="pop" -v -e="pop zkey entropy"

echo "[6/6] export verification key"
$SNARKJS zkey export verificationkey build/circuit_final.zkey build/verification_key.json

echo "done — artifacts in build/"
