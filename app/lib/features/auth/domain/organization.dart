/// A tenant the signed-in user belongs to (Phase 17, D-076).
class OrganizationMembership {
  const OrganizationMembership({
    required this.id,
    required this.name,
    required this.slug,
    required this.status,
    required this.role,
  });

  final String id;
  final String name;
  final String slug;

  /// `trial` | `active` | `suspended`
  final String status;

  /// `org_owner` | `org_admin` | `teacher` | `manager` | `student`
  final String role;

  bool get isSuspended => status == 'suspended';
  bool get isTrial => status == 'trial';

  factory OrganizationMembership.fromJson(Map<String, dynamic> json) {
    return OrganizationMembership(
      id: json['id'] as String,
      name: json['name'] as String? ?? '',
      slug: json['slug'] as String? ?? '',
      status: json['status'] as String? ?? 'active',
      role: json['role'] as String? ?? '',
    );
  }
}
