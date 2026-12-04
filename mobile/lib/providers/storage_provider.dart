import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/errors/exceptions.dart';
import '../data/models/storage_usage_model.dart';
import '../data/repositories/storage_repository.dart';
import 'core_providers.dart';

class StorageNotifier extends StateNotifier<AsyncValue<StorageUsage>> {
  StorageNotifier(this._repository)
    : super(AsyncValue.data(StorageUsage.empty()));

  final StorageRepository _repository;

  Future<void> load() async {
    state = const AsyncValue.loading();
    try {
      final usage = await _repository.usage();
      if (mounted) state = AsyncValue.data(usage);
    } on AppException catch (e) {
      if (mounted) state = AsyncValue.error(e, StackTrace.current);
    }
  }

  Future<void> refresh() => load();
}

final storageUsageProvider =
    StateNotifierProvider<StorageNotifier, AsyncValue<StorageUsage>>((ref) {
      return StorageNotifier(ref.watch(storageRepositoryProvider));
    });
