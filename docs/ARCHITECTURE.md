

## Product Factory — manifest wieloplikowy v2 (fundament)
- `business.delivery_manifest` buduje deterministyczny manifest z mapy względnych ścieżek POSIX do bajtów plików.
- Manifest v2 wiąże każdy plik z rozmiarem i SHA-256; verifier wymaga dokładnego zestawu pól, ścieżek, długości i digestów.
- Limity są stałe: 128 plików, 2 MiB na plik, 8 MiB łącznie. Odrzucane są traversal, ścieżki absolutne/Windows, segmenty niekanoniczne, kontrolne znaki i kolizje nazw bez rozróżniania wielkości liter.
- To wyłącznie prymityw manifestu. Obecny generator i ZIP handover nadal używają schema v1; nie ma jeszcze integracji wieloplikowych ani rozpakowywania.
