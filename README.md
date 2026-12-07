# RTL-Agent

### AI-Powered RTL Analysis and Hardware Verification Platform

RTL-Agent is an AI-powered platform designed to automate and assist the analysis and verification of digital hardware designs described using Register Transfer Level (RTL).

The project combines deterministic HDL analysis, AI-driven reasoning, automated testbench generation, hardware simulation, debugging, and verification traceability in a unified workflow.

The goal is to develop a general-purpose verification assistant capable of understanding RTL designs, identifying potential issues, generating meaningful verification scenarios, executing simulations, and producing evidence-based verification reports.

---

## Key Features

- **RTL Structural Analysis:** Extracts design information, modules, ports, signals, processes, and instances.
- **Hierarchical Analysis:** Examines module hierarchies and interconnections across hierarchical designs.
- **Signal Dependency Analysis:** Identifies relationships between signals and process-level dependencies.
- **AI-Assisted RTL Analysis:** Uses Large Language Models to interpret RTL designs and support verification planning.
- **Automated Testbench Generation:** Generates SystemVerilog testbenches based on the design and verification requirements.
- **HDL Simulation:** Integrates multiple simulation engines to compile and execute hardware verification tests.
- **Automated Debugging:** Supports iterative testbench debugging and repair.
- **Verification Traceability:** Connects verification scenarios with testbench checks and simulation evidence.
- **Verification Reports:** Produces structured JSON and Markdown reports.

## Architecture

RTL-Agent is built around a LangGraph workflow that coordinates specialized agents and deterministic analysis tools.

```text
                  RTL DESIGN
                      |
                      v
             STRUCTURAL ANALYSIS
                      |
                      v
                RTL ANALYST
                      |
                      v
                  LINTING
                      |
                      v
             VERIFICATION PLANNER
                      |
                      v
              TESTBENCH GENERATOR
                      |
                      v
                  SIMULATION
                      |
                +-----+-----+
                |           |
              PASS         FAIL
                |           |
                |      AUTO DEBUG
                |           |
                |      RE-SIMULATION
                |           |
                +-----+-----+
                      |
                      v
             TRACEABILITY ANALYSIS
                      |
                      v
                FINAL REVIEW
                      |
                      v
              VERIFICATION REPORT
```

### Main Components

| Component | Responsibility |
|---|---|
| HDL Frontend | Parses RTL source code and extracts design information |
| RTL Intermediate Representation | Stores the structural representation of the design |
| Structural Analyzers | Analyze hierarchy, signals, and dependencies |
| LangGraph Workflow | Coordinates the AI agents and verification stages |
| Verification Planner | Develops verification scenarios |
| Testbench Generator | Generates simulation testbenches |
| Simulation Manager | Selects and executes simulation engines |
| Debug Agent | Supports iterative debugging |
| Traceability Analyzer | Evaluates scenario-to-testbench traceability |
| Report Writer | Generates verification reports |

## Technology Stack

- **Python**
- **LangGraph**
- **LangChain**
- **DeepSeek API**
- **Pydantic**
- **Verilog / SystemVerilog**
- **VHDL**
- **Verilator**
- **Icarus Verilog**
- **GHDL**
- **Pytest**

## Supported HDL Tools

| Tool | Current integration |
|---|---|
| Verilator | RTL parsing, structural analysis, linting and simulation |
| Icarus Verilog | Verilog/SystemVerilog simulation |
| GHDL | VHDL simulation |

The current structural frontend is based on Verilator and supports Verilog and SystemVerilog. VHDL simulation is integrated through GHDL; structural VHDL analysis is not yet implemented.

## Project Structure

```text
RTL-Agent/
│
├── examples/
│   ├── benchmark_hierarchy/
│   └── vhdl/
│
├── scripts/
│   ├── analyze_benchmark.py
│   ├── run_full_verification.py
│   └── run_structural_pipeline.py
│
├── src/
│   ├── agents/
│   ├── analyzers/
│   ├── extractors/
│   ├── graph/
│   ├── hdl/
│   ├── models/
│   ├── simulators/
│   ├── tools/
│   └── verification/
│
├── tests/
│
├── main.py
├── requirements.txt
├── .env.example
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone git@github.com:CarlosNava1/RTL-Agent-AI-powered-RTL-analysis-and-verification-platform.git

cd RTL-Agent
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv

source .venv/bin/activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Install HDL tools

Install the required external tools using your operating system's package manager:

- Verilator
- Icarus Verilog
- GHDL

Ensure their executables are available in your system PATH.

### 5. Configure the environment

Create your local environment file:

```bash
cp .env.example .env
```

Add your DeepSeek API key:

```env
DEEPSEEK_API_KEY=your_api_key_here
DEEPSEEK_MODEL=deepseek-chat
```

Never commit your `.env` file or expose API credentials.

## Running Tests

Run the complete test suite:

```bash
python -m pytest -q
```

The initial project checkpoint passed **181 automated tests**.

## Benchmark

The repository includes a hierarchical RTL benchmark composed of:

- `system_top`
- `counter`
- `comparator`

The benchmark validates structural extraction, module hierarchy, signal dependencies, and inter-module port connections.

The initial benchmark achieved:

- 3 extracted modules
- 2 module instances
- 13 hierarchical signal nodes
- 7 hierarchical port connections
- 8/8 structural validation checks passed

An end-to-end verification run also successfully generated a testbench and executed a simulation using Icarus Verilog.

These results represent the initial benchmark and are not claims of exhaustive verification or formal correctness.

## Current Development Status

RTL-Agent is an active research and engineering project.

Implemented capabilities include:

- Verilog/SystemVerilog structural parsing through Verilator XML.
- Hierarchical design analysis.
- Signal dependency analysis.
- Multi-file Verilog/SystemVerilog simulation.
- VHDL simulation through GHDL.
- LangGraph-based verification workflow.
- AI-assisted testbench generation.
- Iterative debugging.
- Verification traceability and report generation.

### Roadmap

- Develop a general-purpose RTL analysis engine.
- Extend the language-independent RTL representation.
- Integrate structural VHDL analysis.
- Improve verification coverage measurement.
- Expand specialized analyzers for common hardware architectures.
- Improve testbench generation across HDL languages.
- Strengthen evidence-based verification and reporting.
- Explore formal verification integration.

## Project Vision

The long-term vision of RTL-Agent is to bridge Artificial Intelligence and digital hardware verification.

Rather than relying exclusively on manually written testbenches and circuit-specific scripts, RTL-Agent aims to provide an extensible platform that can reason about unfamiliar RTL designs, plan verification strategies, execute tests, analyze failures, and communicate verification evidence.

**AI for Hardware Design and Verification.**

---

## Author

**Carlos Navarro Juan**

M.Sc. in Artificial Intelligence — Universidad Politécnica de Madrid (UPM)  
B.Sc. in Telecommunications Engineering

[GitHub](https://github.com/CarlosNava1) · [LinkedIn](https://www.linkedin.com/in/carlos-navarro-juan-6305922b9/)
