import 'invitation_model.dart';
import 'user_model.dart';

class FamilyData {
  const FamilyData({required this.members, required this.invitations});

  final List<User> members;
  final List<Invitation> invitations;

  factory FamilyData.fromJson(Map<String, dynamic> json) {
    final rawMembers = json['members'];
    final rawInvitations = json['invitations'];
    return FamilyData(
      members: rawMembers is List
          ? rawMembers
              .whereType<Map>()
              .map((e) => User.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
      invitations: rawInvitations is List
          ? rawInvitations
              .whereType<Map>()
              .map((e) => Invitation.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : const [],
    );
  }

  factory FamilyData.empty() => const FamilyData(members: [], invitations: []);
}
