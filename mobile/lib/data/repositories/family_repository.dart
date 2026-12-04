import '../../core/api/api_endpoints.dart';
import '../models/family_data.dart';
import '../models/folder_model.dart';
import '../models/invitation_model.dart';
import '../models/shared_data.dart';
import '../models/user_model.dart';
import '../services/api_client.dart';

class FamilyRepository {
  const FamilyRepository(this._api);

  final ApiClient _api;

  Future<FamilyData> getFamily() async {
    final response = await _api.get<Map<String, dynamic>>(ApiEndpoints.family);
    return FamilyData.fromJson(asMap(response.data));
  }

  Future<Invitation> invite(String email, {UserRole role = UserRole.member}) async {
    final response = await _api.post<Map<String, dynamic>>(
      ApiEndpoints.familyInvitations,
      data: {'email': email.trim().toLowerCase(), 'role': role.value},
    );
    return Invitation.fromJson(asMap(response.data));
  }

  Future<void> acceptInvitation(String code) async {
    await _api.post(
      ApiEndpoints.familyInvitationsAccept,
      data: {'code': code.trim()},
    );
  }

  Future<User> approve(String userId) async {
    final response = await _api.post<Map<String, dynamic>>(
      ApiEndpoints.familyApprove(userId),
    );
    return User.fromJson(asMap(response.data));
  }

  Future<void> removeMember(String userId) async {
    await _api.delete(ApiEndpoints.familyMember(userId));
  }

  Future<SharedData> getShared() async {
    final response = await _api.get<Map<String, dynamic>>(ApiEndpoints.familyShared);
    return SharedData.fromJson(asMap(response.data));
  }

  Future<Folder> createSharedFolder(String name, {String? parentId}) async {
    final response = await _api.post<Map<String, dynamic>>(
      ApiEndpoints.familyShared,
      data: {
        'name': name.trim(),
        'parent_id': parentId,
      },
    );
    return Folder.fromJson(asMap(response.data));
  }
}
