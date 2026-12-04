import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';

/// Wraps platform connectivity checks so screens can show a friendly
/// offline state instead of a raw socket error.
class ConnectivityService {
  ConnectivityService({Connectivity? connectivity})
      : _connectivity = connectivity ?? Connectivity();

  final Connectivity _connectivity;

  Stream<bool> get onStatusChanged => _connectivity.onConnectivityChanged
      .map((results) => results.any((r) => r != ConnectivityResult.none))
      .distinct();

  Future<bool> get isOnline async {
    try {
      final results = await _connectivity.checkConnectivity();
      return results.any((r) => r != ConnectivityResult.none);
    } catch (_) {
      return true; // Let the request decide; don't block on plugin failures.
    }
  }
}
