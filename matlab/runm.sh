#!/bin/zsh
# MATLAB 启动偶发 LicenseLogger 崩溃：失败自动重试
for i in 1 2 3; do
  out=$(matlab -nodisplay -nosplash -batch "$1" 2>&1)
  if ! echo "$out" | grep -q "fatal error"; then echo "$out" | tail -8; exit 0; fi
  echo "retry $i"
done
