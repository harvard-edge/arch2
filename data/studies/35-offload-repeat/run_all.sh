#!/bin/sh
# Start the five planned runs from the repository root, each one when the plan's conditions hold.
# Every attempt goes through data/run_study.py, which logs it. A finished run is never repeated.
D=data/studies/35-offload-repeat
quiet() {
  pmset -g batt | head -1 | grep -q "AC Power" && sysctl -n vm.loadavg | awk '{exit !($2 < 5.6)}'
}
for r in 1 2 3 4 5; do
  tries=0
  until [ -f "$D/raw/run-$r.csv" ]; do
    until quiet; do sleep 5; done
    caffeinate -i python3 data/run_study.py 35-offload-repeat --expected 30 120 --reason "planned run $r" \
      --inputs "$D/PLAN.md" "$D/collect.py" -- python3 collect.py --run-id "$r"
    tries=$((tries + 1))
    if [ ! -f "$D/raw/run-$r.csv" ]; then
      if [ "$tries" -ge 5 ]; then echo "stopped: run $r did not finish in five attempts"; exit 1; fi
      sleep 60
    fi
  done
done
echo "all five runs finished"
