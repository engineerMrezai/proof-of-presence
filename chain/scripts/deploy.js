// Deploys the registry and writes its address to deployment.local.json for the Python side.
const fs = require("fs");
const path = require("path");
const { ethers, network } = require("hardhat");

async function main() {
  const [coordinator] = await ethers.getSigners();

  const Registry = await ethers.getContractFactory("AttendanceSessionRegistry");
  const registry = await Registry.deploy(coordinator.address);
  await registry.waitForDeployment();

  const info = {
    network: network.name,
    contract: "AttendanceSessionRegistry",
    address: await registry.getAddress(),
    coordinator: coordinator.address,
    deployedAt: new Date().toISOString(),
  };

  const outPath = path.join(__dirname, "..", "deployment.local.json");
  fs.writeFileSync(outPath, JSON.stringify(info, null, 2));

  console.log(`AttendanceSessionRegistry deployed at ${info.address}`);
  console.log(`Coordinator: ${info.coordinator}`);
  console.log(`Wrote ${outPath}`);
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
