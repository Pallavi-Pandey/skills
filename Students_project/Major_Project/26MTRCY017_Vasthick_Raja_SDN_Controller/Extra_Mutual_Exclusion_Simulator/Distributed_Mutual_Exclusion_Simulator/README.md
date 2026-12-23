# Distributed Mutual Exclusion Simulator

Simulates four algorithms that let processes share a critical section by message passing:
Centralized, Lamport, Ricart-Agrawala and Token Ring.

## Run
    python main.py                      # compare all four
    python main.py -a ricart            # event log for one algorithm
    python main.py -a token -n 4 -r 1   # 4 processes, 1 entry each
    python main.py -n 10 -q             # compare with 10 processes

Options: `-a` algorithm, `-n` processes, `-r` entries per process, `-s` random seed, `-q` hide log.

The program stops with an error if two processes are ever inside the critical
section together, or if a request is never served.
