const { expect } = require("chai");
const { ethers } = require("hardhat");
const { loadFixture } = require("@nomicfoundation/hardhat-toolbox/network-helpers");

const SessionStatus = { NonExistent: 0n, Active: 1n, Closed: 2n };

describe("AttendanceSessionRegistry", function () {
  async function deployFixture() {
    const [coordinator, student1, student2, student3, outsider] = await ethers.getSigners();
    const Registry = await ethers.getContractFactory("AttendanceSessionRegistry", coordinator);
    const registry = await Registry.deploy(coordinator.address);

    const sessionId = ethers.id("session-1");
    const nonce = ethers.id("nonce-1");
    const selected = [student1.address, student2.address, student3.address];
    return { registry, coordinator, student1, student2, student3, outsider, sessionId, nonce, selected };
  }

  async function startedSessionFixture() {
    const ctx = await deployFixture();
    await ctx.registry.startSession(ctx.sessionId, ctx.selected, ctx.nonce);
    return ctx;
  }

  // the challenge is per-student now, so a response must be signed by that student
  async function signFor(registry, sessionId, signer) {
    const challenge = await registry.challengeFor(sessionId, signer.address);
    return signer.signMessage(ethers.getBytes(challenge));
  }

  describe("deployment", function () {
    it("stores the coordinator address", async function () {
      const { registry, coordinator } = await loadFixture(deployFixture);
      expect(await registry.coordinator()).to.equal(coordinator.address);
    });

    it("rejects a zero coordinator address", async function () {
      const Registry = await ethers.getContractFactory("AttendanceSessionRegistry");
      await expect(Registry.deploy(ethers.ZeroAddress)).to.be.revertedWith("Coordinator address required");
    });
  });

  describe("startSession", function () {
    it("derives a per-student Challenge = keccak256(sessionId || nonce || student)", async function () {
      const { registry, sessionId, nonce, selected, student1, student2 } = await loadFixture(deployFixture);
      await registry.startSession(sessionId, selected, nonce);

      const expected = ethers.solidityPackedKeccak256(
        ["bytes32", "bytes32", "address"], [sessionId, nonce, student1.address]
      );
      expect(await registry.challengeFor(sessionId, student1.address)).to.equal(expected);
      // and it must differ per student, which is what blocks cross-student replay
      expect(await registry.challengeFor(sessionId, student1.address)).to.not.equal(
        await registry.challengeFor(sessionId, student2.address)
      );
    });

    it("activates the session and records the selected students", async function () {
      const { registry, sessionId, selected } = await loadFixture(startedSessionFixture);
      const session = await registry.getSession(sessionId);
      expect(session.status).to.equal(SessionStatus.Active);
      expect(session.selectedCount).to.equal(BigInt(selected.length));
      expect(await registry.getSelectedStudents(sessionId)).to.deep.equal(selected);
      for (const s of selected) expect(await registry.isSelected(sessionId, s)).to.be.true;
    });

    it("emits SessionStarted", async function () {
      const { registry, sessionId, nonce, selected } = await loadFixture(deployFixture);
      await expect(registry.startSession(sessionId, selected, nonce)).to.emit(registry, "SessionStarted");
    });

    it("reverts for a non-coordinator caller", async function () {
      const { registry, outsider, sessionId, nonce, selected } = await loadFixture(deployFixture);
      await expect(
        registry.connect(outsider).startSession(sessionId, selected, nonce)
      ).to.be.revertedWithCustomError(registry, "OnlyCoordinator");
    });

    it("reverts on duplicate sessionId", async function () {
      const { registry, sessionId, nonce, selected } = await loadFixture(startedSessionFixture);
      await expect(
        registry.startSession(sessionId, selected, nonce)
      ).to.be.revertedWithCustomError(registry, "SessionAlreadyExists");
    });

    it("reverts on empty selection", async function () {
      const { registry, sessionId, nonce } = await loadFixture(deployFixture);
      await expect(registry.startSession(sessionId, [], nonce)).to.be.revertedWithCustomError(
        registry,
        "EmptySelection"
      );
    });

    it("reverts on duplicate or zero student addresses", async function () {
      const { registry, sessionId, nonce, student1 } = await loadFixture(deployFixture);
      await expect(
        registry.startSession(sessionId, [student1.address, student1.address], nonce)
      ).to.be.revertedWithCustomError(registry, "DuplicateStudent");
      await expect(
        registry.startSession(sessionId, [ethers.ZeroAddress], nonce)
      ).to.be.revertedWithCustomError(registry, "DuplicateStudent");
    });
  });

  describe("submitResponse", function () {
    it("records a selected student's signed challenge and emits ResponseSubmitted", async function () {
      const { registry, sessionId, student1 } = await loadFixture(startedSessionFixture);
      const signature = await signFor(registry, sessionId, student1);

      await expect(registry.submitResponse(sessionId, student1.address, signature))
        .to.emit(registry, "ResponseSubmitted")
        .withArgs(sessionId, student1.address, (t) => t > 0n);

      const response = await registry.getResponse(sessionId, student1.address);
      expect(response.responded).to.be.true;
      expect(response.signature).to.equal(signature);
      expect((await registry.getSession(sessionId)).respondedCount).to.equal(1n);
    });

    it("reverts for a student that was not selected", async function () {
      const { registry, sessionId, outsider } = await loadFixture(startedSessionFixture);
      await expect(
        registry.submitResponse(sessionId, outsider.address, "0x01")
      ).to.be.revertedWithCustomError(registry, "StudentNotSelected");
    });

    it("reverts on a second response from the same student", async function () {
      const { registry, sessionId, student1 } = await loadFixture(startedSessionFixture);
      const signature = await signFor(registry, sessionId, student1);
      await registry.submitResponse(sessionId, student1.address, signature);
      await expect(
        registry.submitResponse(sessionId, student1.address, signature)
      ).to.be.revertedWithCustomError(registry, "AlreadyResponded");
    });

    it("rejects a forged signature instead of storing it", async function () {
      const { registry, sessionId, student1 } = await loadFixture(startedSessionFixture);
      await expect(
        registry.submitResponse(sessionId, student1.address, "0x" + "ab".repeat(65))
      ).to.be.revertedWithCustomError(registry, "InvalidSignature");
    });

    it("rejects another student's signature replayed into this slot", async function () {
      const { registry, sessionId, student1, student2 } = await loadFixture(startedSessionFixture);
      const student2Sig = await signFor(registry, sessionId, student2);
      await expect(
        registry.submitResponse(sessionId, student1.address, student2Sig)
      ).to.be.revertedWithCustomError(registry, "InvalidSignature");
    });

    it("accepts a genuine signature no matter who relays it", async function () {
      const { registry, sessionId, student1, outsider } = await loadFixture(startedSessionFixture);
      const signature = await signFor(registry, sessionId, student1);
      await registry.connect(outsider).submitResponse(sessionId, student1.address, signature);
      expect((await registry.getResponse(sessionId, student1.address)).responded).to.be.true;
    });

    it("reverts on an empty signature", async function () {
      const { registry, sessionId, student1 } = await loadFixture(startedSessionFixture);
      await expect(
        registry.submitResponse(sessionId, student1.address, "0x")
      ).to.be.revertedWithCustomError(registry, "EmptySignature");
    });

    it("reverts when the session is not active", async function () {
      const { registry, sessionId, student1 } = await loadFixture(deployFixture);
      await expect(
        registry.submitResponse(sessionId, student1.address, "0x01")
      ).to.be.revertedWithCustomError(registry, "SessionNotActive");
    });
  });

  describe("closeSession", function () {
    it("closes the session and stores the IPFS CIDs", async function () {
      const { registry, sessionId } = await loadFixture(startedSessionFixture);
      await expect(registry.closeSession(sessionId, "QmModelCID", "QmLogCID"))
        .to.emit(registry, "SessionClosed");

      const session = await registry.getSession(sessionId);
      expect(session.status).to.equal(SessionStatus.Closed);
      expect(session.modelCID).to.equal("QmModelCID");
      expect(session.logCID).to.equal("QmLogCID");
      expect(session.closedAt).to.be.greaterThan(0n);
    });

    it("reverts for a non-coordinator caller", async function () {
      const { registry, outsider, sessionId } = await loadFixture(startedSessionFixture);
      await expect(
        registry.connect(outsider).closeSession(sessionId, "a", "b")
      ).to.be.revertedWithCustomError(registry, "OnlyCoordinator");
    });

    it("rejects responses after the session is closed", async function () {
      const { registry, sessionId, student1 } = await loadFixture(startedSessionFixture);
      await registry.closeSession(sessionId, "a", "b");
      await expect(
        registry.submitResponse(sessionId, student1.address, "0x01")
      ).to.be.revertedWithCustomError(registry, "SessionNotActive");
    });

    it("cannot close the same session twice", async function () {
      const { registry, sessionId } = await loadFixture(startedSessionFixture);
      await registry.closeSession(sessionId, "a", "b");
      await expect(registry.closeSession(sessionId, "a", "b")).to.be.revertedWithCustomError(
        registry,
        "SessionNotActive"
      );
    });
  });

  describe("views", function () {
    it("revert with SessionNotFound for unknown sessions", async function () {
      const { registry } = await loadFixture(deployFixture);
      const unknown = ethers.id("no-such-session");
      await expect(registry.getSession(unknown)).to.be.revertedWithCustomError(registry, "SessionNotFound");
      await expect(registry.getSelectedStudents(unknown)).to.be.revertedWithCustomError(
        registry,
        "SessionNotFound"
      );
    });

    it("full lifecycle: start → all respond → close", async function () {
      const { registry, sessionId, selected, student1, student2, student3 } =
        await loadFixture(startedSessionFixture);
      for (const [i, signer] of [student1, student2, student3].entries()) {
        await registry.submitResponse(sessionId, signer.address, await signFor(registry, sessionId, signer));
        expect((await registry.getSession(sessionId)).respondedCount).to.equal(BigInt(i + 1));
      }
      await registry.closeSession(sessionId, "QmM", "QmL");
      const session = await registry.getSession(sessionId);
      expect(session.status).to.equal(SessionStatus.Closed);
      expect(session.respondedCount).to.equal(BigInt(selected.length));
    });
  });
});
