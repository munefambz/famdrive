import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/errors/exceptions.dart';
import '../data/models/shared_data.dart';
import '../data/repositories/family_repository.dart';
import 'core_providers.dart';

class SharedNotifier extends StateNotifier<AsyncValue<SharedData>> {
  SharedNotifier(this._repository) : super(const AsyncValue.loading());

  final FamilyRepository _repository;

  Future<void> load() async {
    state = const AsyncValue.loading();
    try {
      final data = await _repository.getShared();
      if (mounted) state = AsyncValue.data(data);
    } on AppException catch (e) {
      if (mounted) state = AsyncValue.error(e, StackTrace.current);
    }
  }

  Future<void> refresh() => load();

  Future<void> createFolder(String name) async {
    await _repository.createSharedFolder(name);
    await load();
  }
}

final sharedProvider =
    StateNotifierProvider<SharedNotifier, AsyncValue<SharedData>>((ref) {
  return SharedNotifier(ref.watch(familyRepositoryProvider));
});
