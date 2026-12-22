#!/bin/zsh -f
set -e
clear
printf 'СЕМИНАР 7 — проверка прав app-sa\n\n'
printf '$ kubectl --context seminar7 auth can-i list pods -n demo --as=system:serviceaccount:demo:app-sa\n'
kubectl --context seminar7 auth can-i list pods -n demo --as=system:serviceaccount:demo:app-sa
printf '\n$ kubectl --context seminar7 auth can-i delete pods -n demo --as=system:serviceaccount:demo:app-sa\n'
kubectl --context seminar7 auth can-i delete pods -n demo --as=system:serviceaccount:demo:app-sa || true
printf '\n$ kubectl --context seminar7 auth can-i list secrets -n demo --as=system:serviceaccount:demo:app-sa\n'
kubectl --context seminar7 auth can-i list secrets -n demo --as=system:serviceaccount:demo:app-sa || true
printf '\n$ kubectl --context seminar7 auth can-i list pods -n demo --as=system:serviceaccount:demo:default\n'
kubectl --context seminar7 auth can-i list pods -n demo --as=system:serviceaccount:demo:default || true
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
