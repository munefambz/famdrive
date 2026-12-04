import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/errors/exceptions.dart';
import '../data/models/family_data.dart';
import '../data/models/invitation_model.dart';
import '../data/models/user_model.dart';
import '../data/repositories/family_repository.dart';
import 'core_providers.dart';

class FamilyState {
  const FamilyState({
    this.data = const FamilyData(members: [], invitations: []),
    this.loading = false,
    this.error,
    this.busy = false,
  });

  final FamilyData data;
  final bool loading;
  final String? error;
  final bool busy;

  List<User> get members => data.members;
  List<Invitation> get invitations => data.invitations;
  bool get isEmpty => !loading && members.isEmpty && error == null;

  FamilyState copyWith({
    FamilyData? data,
    bool? loading,
    String? error,
    bool clearError = false,
    bool? busy,
  }) {
    return FamilyState(
      data: data ?? this.data,
      loading: loading ?? this.loading,
      error: clearError ? null : error ?? this.error,
      busy: busy ?? this.busy,
    );
  }
}

class FamilyNotifier extends StateNotifier<FamilyState> {
  FamilyNotifier(this._repository) : super(const FamilyState());

  final FamilyRepository _repository;

  Future<void> load() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final data = await _repository.getFamily();
      if (mounted) state = state.copyWith(data: data, loading: false);
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(loading: false, error: e.message);
    }
  }

  Future<Invitation?> invite(String email) async {
    state = state.copyWith(busy: true, clearError: true);
    try {
      final invitation = await _repository.invite(email);
      await load();
      return invitation;
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(busy: false, error: e.message);
      return null;
    } finally {
      if (mounted) state = state.copyWith(busy: false);
    }
  }

  Future<bool> approve(String userId) async {
    try {
      final updated = await _repository.approve(userId);
      if (mounted) {
        state = state.copyWith(
          data: FamilyData(
            members: state.members
                .map((m) => m.id == userId ? updated : m)
                .toList(),
            invitations: state.invitations,
          ),
        );
      }
      return true;
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(error: e.message);
      return false;
    }
  }

  Future<bool> remove(String userId) async {
    try {
      await _repository.removeMember(userId);
      if (mounted) {
        state = state.copyWith(
          data: FamilyData(
            members: state.members.where((m) => m.id != userId).toList(),
            invitations: state.invitations,
          ),
        );
      }
      return true;
    } on AppException catch (e) {
      if (mounted) state = state.copyWith(error: e.message);
      return false;
    }
  }
}

final familyProvider =
    StateNotifierProvider<FamilyNotifier, FamilyState>((ref) {
  return FamilyNotifier(ref.watch(familyRepositoryProvider));
});
