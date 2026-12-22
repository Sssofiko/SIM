#!/bin/zsh -f
set -e
clear
printf 'СЕМИНАР 7 — кластер и минимальная роль\n\n'
printf '$ kubectl --context seminar7 get nodes\n'
kubectl --context seminar7 get nodes
printf '\n$ kubectl --context seminar7 describe role pod-reader -n demo\n'
kubectl --context seminar7 describe role pod-reader -n demo
printf '\n$ kubectl --context seminar7 describe rolebinding read-pods -n demo\n'
kubectl --context seminar7 describe rolebinding read-pods -n demo
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
