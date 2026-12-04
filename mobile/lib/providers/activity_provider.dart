import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/errors/exceptions.dart';
import '../data/models/activity_model.dart';
import '../data/models/api_list.dart';
import '../data/repositories/activity_repository.dart';
import 'core_providers.dart';

class ActivityNotifier extends StateNotifier<AsyncValue<List<Activity>>> {
  ActivityNotifier(this._repository) : super(const AsyncValue.loading());

  final ActivityRepository _repository;

  Future<void> load() async {
    state = const AsyncValue.loading();
    try {
      final ApiList<Activity> result =
          await _repository.list(page: 1, pageSize: 20);
      if (mounted) state = AsyncValue.data(result.items);
    } on AppException catch (e) {
      if (mounted) state = AsyncValue.error(e, StackTrace.current);
    }
  }

  Future<void> refresh() => load();
}

final activityProvider =
    StateNotifierProvider<ActivityNotifier, AsyncValue<List<Activity>>>((ref) {
  return ActivityNotifier(ref.watch(activityRepositoryProvider));
});
