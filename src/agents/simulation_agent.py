from src.graph.state import RTLAgentState
from src.simulators.manager import (
    run_simulation,
    run_simulation_files,
)


def simulate_rtl(state: RTLAgentState) -> dict:
    attempt = state.get("retry_count", 0)
    testbench = state["testbench"]
    requested_simulator = state.get("simulator", "auto")

    source_files = state.get("rtl_source_files")

    print(
        f"[Simulation Agent] Running simulation "
        f"(repair attempt: {attempt})..."
    )
    print(
        f"[Simulation Agent] Requested simulator: "
        f"{requested_simulator}"
    )

    inject_error = (
        state.get("inject_testbench_error", False)
        and attempt == 0
    )

    if inject_error:
        print(
            "[Simulation Agent] Injecting intentional syntax error..."
        )
        testbench += "\nTHIS_IS_AN_INTENTIONAL_SYNTAX_ERROR\n"

    if source_files:
        print(
            f"[Simulation Agent] Multi-file mode: "
            f"{len(source_files)} RTL source files."
        )

        result = run_simulation_files(
            source_files=source_files,
            testbench=testbench,
            simulator=requested_simulator,
            timeout=state.get("simulation_timeout", 30),
            include_dirs=state.get("rtl_include_dirs"),
            defines=state.get("rtl_defines"),
        )
    else:
        result = run_simulation(
            rtl_code=state["rtl_code"],
            testbench=testbench,
            simulator=requested_simulator,
            timeout=state.get("simulation_timeout", 30),
        )

    compile_success = result.get("compile_success", False)
    simulation_success = result.get("simulation_success", False)
    output = result.get("output", "")
    selected_simulator = result.get("simulator", "none")

    if not compile_success:
        print("[Simulation Agent] Compilation FAILED.")
        status = "compilation_failed"
    elif not simulation_success:
        print("[Simulation Agent] Simulation FAILED.")
        status = "simulation_failed"
    else:
        print(
            f"[Simulation Agent] Simulation PASSED "
            f"using {selected_simulator}."
        )
        status = "simulation_completed"

    simulation_history = state.get(
        "simulation_history", []
    ).copy()

    simulation_history.append({
        "attempt": attempt,
        "phase": "initial" if attempt == 0 else "repair",
        "simulator": selected_simulator,
        "requested_simulator": requested_simulator,
        "source_files": list(source_files or []),
        "status": result.get("status"),
        "compile_success": compile_success,
        "simulation_success": simulation_success,
        "execution_success": result.get(
            "execution_success", False
        ),
        "verification_passed": result.get(
            "verification_passed", False
        ),
        "compile_duration_seconds": result.get(
            "compile_duration_seconds", 0.0
        ),
        "simulation_duration_seconds": result.get(
            "simulation_duration_seconds", 0.0
        ),
        "output": output,
    })

    testbench_history = state.get(
        "testbench_history", []
    ).copy()

    testbench_history.append({
        "attempt": attempt,
        "phase": "initial" if attempt == 0 else "repair",
        "simulator": selected_simulator,
        "source": testbench,
    })

    return {
        "testbench": testbench,
        "simulation_compile_success": compile_success,
        "simulation_success": simulation_success,
        "simulation_output": output,
        "simulation_history": simulation_history,
        "testbench_history": testbench_history,
        "simulation_engine": selected_simulator,
        "simulation_result": result,
        "status": status,
    }
