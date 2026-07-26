pragma circom 2.0.0;

include "circomlib/circuits/comparators.circom";
include "circomlib/circuits/bitify.circom";

// Proves weighted-MSE(S_real, S_hat) < eps_max without revealing S_real or e_i.
// Every input is fixed-point at scale 1000 (integer value = real * 1000).
template Bounded(nBits, maxVal) {
    signal input in;
    component bits = Num2Bits(nBits);
    bits.in <== in;
    component le = LessEqThan(nBits);
    le.in[0] <== in;
    le.in[1] <== maxVal;
    le.out === 1;
}

template ErrorThreshold() {
    signal input E;     // private: S_real components
    signal input Q;
    signal input D;
    signal input Ehat;  // public: S_hat components
    signal input Qhat;
    signal input Dhat;
    signal input a1;    // public: alphas (x1000)
    signal input a2;
    signal input a3;
    signal input eps;   // public: eps_max (x1000)
    signal output ok;

    component bE = Bounded(11, 1000); bE.in <== E;
    component bQ = Bounded(11, 1000); bQ.in <== Q;
    component bD = Bounded(11, 1000); bD.in <== D;

    signal dE; dE <== E - Ehat;
    signal dQ; dQ <== Q - Qhat;
    signal dD; dD <== D - Dhat;

    signal sqE; sqE <== dE * dE;
    signal sqQ; sqQ <== dQ * dQ;
    signal sqD; sqD <== dD * dD;

    signal tE; tE <== a1 * sqE;
    signal tQ; tQ <== a2 * sqQ;
    signal tD; tD <== a3 * sqD;

    signal e; e <== tE + tQ + tD;
    signal rhs; rhs <== eps * 1000000;

    component cmp = LessThan(40);
    cmp.in[0] <== e;
    cmp.in[1] <== rhs;
    ok <== cmp.out;
    ok === 1;
}

component main {public [Ehat, Qhat, Dhat, a1, a2, a3, eps]} = ErrorThreshold();
