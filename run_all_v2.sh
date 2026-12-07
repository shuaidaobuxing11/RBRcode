#!/bin/zsh
# sim2 v2.1 全部预验证实验（顺序执行，结果写 results/）
cd "$(dirname "$0")"
for e in policy ready regime proactive; do .venv/bin/python run_v2.py $e; done
.venv/bin/python theory_check.py > results/log_theory.txt 2>&1
.venv/bin/python power.py > results/log_power.txt 2>&1
echo ALLDONE
