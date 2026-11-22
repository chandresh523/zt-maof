// Hardhat is used only as an in-process EVM (EDR) with the Prague hardfork.
// Contracts are compiled by scripts/build.js with solc-js; `hardhat compile`
// is never run, so Hardhat never tries to download a compiler.
module.exports = {
  defaultNetwork: "hardhat",
  networks: {
    hardhat: {
      hardfork: "prague",
      chainId: 31337,
      blockGasLimit: 36_000_000,
      initialBaseFeePerGas: 0,
      accounts: { count: 40, accountsBalance: "1000000000000000000000000" }, // 1e6 ETH each
    },
  },
};
