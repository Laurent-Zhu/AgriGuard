from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.workers.models import Worker

from .models import UserProfile


class AuthApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.manager = User.objects.create_user(
            username='manager01',
            password='123456',
        )
        UserProfile.objects.create(
            user=self.manager,
            name='王经理',
            role=UserProfile.ROLE_MANAGER,
            phone='13900000000',
        )
        self.farmer = User.objects.create_user(
            username='farmer01',
            password='123456',
        )
        UserProfile.objects.create(
            user=self.farmer,
            name='测试农户',
            role=UserProfile.ROLE_FARMER,
            phone='13800000000',
        )
        self.worker = User.objects.create_user(
            username='worker01',
            password='123456',
        )
        UserProfile.objects.create(
            user=self.worker,
            name='worker01',
            role=UserProfile.ROLE_WORKER,
            phone='13800000001',
        )
        self.worker_archive = Worker.objects.create(
            user=self.worker,
            name='worker01',
            skill_tags=['seed'],
            status='idle',
            area='zone-a',
        )

    def login_token(self, username='manager01', password='123456'):
        response = self.client.post(
            '/api/auth/login/',
            {'username': username, 'password': password},
            format='json',
        )
        return response.data['data']['token']

    def auth_as_manager(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.login_token()}')

    def auth_as(self, username, password='123456'):
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {self.login_token(username=username, password=password)}'
        )

    def test_legacy_v1_login_path_still_returns_access_token(self):
        response = self.client.post(
            '/api/v1/auth/login',
            {'username': 'manager01', 'password': '123456'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertIn('access_token', response.data['data'])

    def test_task_login_success_returns_contract_shape(self):
        response = self.client.post(
            '/api/auth/login/',
            {'username': 'manager01', 'password': '123456'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 0)
        self.assertEqual(response.data['message'], '登录成功')
        self.assertIn('token', response.data['data'])
        self.assertEqual(
            response.data['data']['user'],
            {
                'id': self.manager.id,
                'username': 'manager01',
                'role': 'manager',
            },
        )

    def test_login_backfills_missing_demo_profile_and_returns_role(self):
        self.farmer.profile.delete()

        response = self.client.post(
            '/api/v1/auth/login',
            {'username': 'farmer01', 'password': '123456'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['user']['name'], '张三')
        self.assertEqual(response.data['data']['user']['role'], UserProfile.ROLE_FARMER)

        self.farmer.refresh_from_db()
        self.assertEqual(self.farmer.profile.name, '张三')
        self.assertEqual(self.farmer.profile.role, UserProfile.ROLE_FARMER)
        self.assertEqual(self.farmer.profile.status, UserProfile.STATUS_ACTIVE)

    def test_manager_can_list_users(self):
        self.auth_as_manager()

        response = self.client.get('/api/admin/users/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 0)
        self.assertEqual(len(response.data['data']), 3)

    def test_manager_can_create_user_with_hashed_password(self):
        self.auth_as_manager()

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'worker02',
                'password': '123456',
                'name': '测试工人',
                'role': 'worker',
                'phone': '13700000000',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['code'], 0)
        self.assertEqual(response.data['message'], '用户创建成功')
        self.assertEqual(response.data['data']['status'], UserProfile.STATUS_ACTIVE)

        user = User.objects.get(username='worker02')
        self.assertNotEqual(user.password, '123456')
        self.assertTrue(user.check_password('123456'))
        self.assertEqual(user.profile.role, UserProfile.ROLE_WORKER)
        self.assertEqual(user.profile.phone, '13700000000')
        worker = Worker.objects.get(user=user)
        self.assertEqual(worker.name, user.profile.name)
        self.assertEqual(worker.skill_tags, [])
        self.assertEqual(worker.area, '')
        self.assertEqual(worker.status, 'offline')

    def test_manager_can_create_non_worker_without_worker_archive(self):
        self.auth_as_manager()

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'farmer02',
                'password': '123456',
                'name': 'farmer02',
                'role': 'farmer',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username='farmer02')
        self.assertFalse(Worker.objects.filter(user=user).exists())

    def test_manager_can_update_user_profile_role_username_and_password(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.farmer.id}/',
            {
                'username': 'farmer01_updated',
                'name': '农户新名字',
                'role': 'worker',
                'phone': '13600000000',
                'password': '654321',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 0)
        self.assertEqual(response.data['data']['username'], 'farmer01_updated')
        self.assertEqual(response.data['data']['name'], '农户新名字')
        self.assertEqual(response.data['data']['role'], UserProfile.ROLE_WORKER)
        self.assertEqual(response.data['data']['phone'], '13600000000')

        self.farmer.refresh_from_db()
        self.farmer.profile.refresh_from_db()
        self.assertEqual(self.farmer.username, 'farmer01_updated')
        self.assertTrue(self.farmer.check_password('654321'))
        self.assertEqual(self.farmer.profile.name, '农户新名字')
        self.assertEqual(self.farmer.profile.role, UserProfile.ROLE_WORKER)
        worker = Worker.objects.get(user=self.farmer)
        self.assertEqual(worker.name, '农户新名字')

    def test_manager_update_rejects_duplicate_username(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.farmer.id}/',
            {
                'username': 'worker01',
                'name': '测试农户',
                'role': 'farmer',
                'phone': '13800000000',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)
        self.assertIn('用户名已存在', response.data['message'])

    def test_create_user_rejects_duplicate_username(self):
        self.auth_as_manager()

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'farmer01',
                'password': '123456',
                'role': 'farmer',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)
        self.assertIn('用户名已存在', response.data['message'])

    def test_create_user_rejects_invalid_role(self):
        self.auth_as_manager()

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'guest01',
                'password': '123456',
                'role': 'guest',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)

    def test_create_user_rejects_weak_password(self):
        self.auth_as_manager()

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'guest01',
                'password': '12345',
                'role': 'farmer',
                'name': '测试用户',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)
        self.assertIn('密码', response.data['message'])

    def test_create_user_rejects_password_with_invalid_characters(self):
        self.auth_as_manager()

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'guest01',
                'password': 'abc@123',
                'role': 'farmer',
                'name': '测试用户',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)
        self.assertIn('密码', response.data['message'])

    def test_create_user_rejects_invalid_phone(self):
        self.auth_as_manager()

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'guest01',
                'password': '123456',
                'role': 'farmer',
                'name': '测试用户',
                'phone': '123',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)
        self.assertIn('手机号', response.data['message'])

    def test_update_user_rejects_invalid_phone(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.farmer.id}/',
            {
                'username': 'farmer01',
                'name': '测试农户',
                'role': 'farmer',
                'phone': '123',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)
        self.assertIn('手机号', response.data['message'])

    def test_update_user_rejects_weak_password(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.farmer.id}/',
            {
                'username': 'farmer01',
                'name': '测试农户',
                'role': 'farmer',
                'phone': '13800000000',
                'password': '123',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 400)
        self.assertIn('密码', response.data['message'])

    def test_anonymous_user_gets_401_on_admin_api(self):
        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'worker01',
                'password': '123456',
                'role': 'worker',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 401)

    def test_non_manager_gets_403_on_admin_api(self):
        token = self.login_token(username='farmer01', password='123456')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        response = self.client.post(
            '/api/admin/users/',
            {
                'username': 'worker01',
                'password': '123456',
                'role': 'worker',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 403)

    def test_manager_can_disable_user_and_disabled_user_cannot_login(self):
        self.auth_as_manager()

        response = self.client.patch(f'/api/admin/users/{self.farmer.id}/disable/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], '用户已停用')
        self.farmer.refresh_from_db()
        self.farmer.profile.refresh_from_db()
        self.assertFalse(self.farmer.is_active)
        self.assertEqual(self.farmer.profile.status, UserProfile.STATUS_DISABLED)

        self.client.credentials()
        login_response = self.client.post(
            '/api/auth/login/',
            {'username': 'farmer01', 'password': '123456'},
            format='json',
        )

        self.assertEqual(login_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(login_response.data['code'], 403)

    def test_manager_can_disable_worker_without_deleting_worker_archive(self):
        self.auth_as_manager()

        response = self.client.patch(f'/api/admin/users/{self.worker.id}/disable/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(Worker.objects.filter(user=self.worker).exists())

    def test_manager_can_enable_disabled_user(self):
        self.auth_as_manager()
        self.farmer.is_active = False
        self.farmer.save(update_fields=['is_active'])
        self.farmer.profile.status = UserProfile.STATUS_DISABLED
        self.farmer.profile.save(update_fields=['status'])

        response = self.client.patch(f'/api/admin/users/{self.farmer.id}/enable/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 0)
        self.assertEqual(response.data['data']['id'], self.farmer.id)
        self.assertEqual(response.data['data']['status'], UserProfile.STATUS_ACTIVE)
        self.assertTrue(response.data['data']['is_active'])
        self.farmer.refresh_from_db()
        self.farmer.profile.refresh_from_db()
        self.assertTrue(self.farmer.is_active)
        self.assertEqual(self.farmer.profile.status, UserProfile.STATUS_ACTIVE)

    def test_enable_disabled_worker_restores_archive_and_worker_list(self):
        self.auth_as_manager()
        self.worker.is_active = False
        self.worker.save(update_fields=['is_active'])
        self.worker.profile.status = UserProfile.STATUS_DISABLED
        self.worker.profile.save(update_fields=['status'])

        enable_resp = self.client.patch(f'/api/admin/users/{self.worker.id}/enable/')
        self.assertEqual(enable_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(Worker.objects.filter(user=self.worker).exists())

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.login_token()}')
        list_resp = self.client.get('/api/v1/workers/')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        worker_ids = {item['worker_id'] for item in list_resp.data['data']['items']}
        self.assertIn(self.worker_archive.id, worker_ids)

    def test_enable_worker_recreates_archive_after_worker_delete(self):
        self.auth_as_manager()
        worker_id = self.worker_archive.id
        self.worker_archive.delete()

        enable_resp = self.client.patch(f'/api/admin/users/{self.worker.id}/enable/')
        self.assertEqual(enable_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(Worker.objects.filter(user=self.worker).exists())

        restored = Worker.objects.get(user=self.worker)
        self.assertNotEqual(restored.id, worker_id)
        self.assertEqual(restored.status, 'idle')

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.login_token()}')
        list_resp = self.client.get('/api/v1/workers/')
        worker_ids = {item['worker_id'] for item in list_resp.data['data']['items']}
        self.assertIn(restored.id, worker_ids)

    def test_repeated_enable_active_user_does_not_500(self):
        self.auth_as_manager()

        response = self.client.patch(f'/api/admin/users/{self.farmer.id}/enable/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['status'], UserProfile.STATUS_ACTIVE)

    def test_farmer_and_worker_cannot_enable_user(self):
        for username, target_id in [('farmer01', self.worker.id), ('worker01', self.farmer.id)]:
            token = self.login_token(username=username, password='123456')
            self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
            response = self.client.patch(f'/api/admin/users/{target_id}/enable/')
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(response.data['code'], 403)

    def test_anonymous_user_gets_401_on_enable_user(self):
        response = self.client.patch(f'/api/admin/users/{self.farmer.id}/enable/')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 401)

    def test_enable_user_returns_404_for_missing_user(self):
        self.auth_as_manager()

        response = self.client.patch('/api/admin/users/99999/enable/')

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 404)

    def test_disabled_user_token_cannot_access_admin_api(self):
        token = self.login_token(username='farmer01', password='123456')
        self.farmer.is_active = False
        self.farmer.save(update_fields=['is_active'])
        self.farmer.profile.status = UserProfile.STATUS_DISABLED
        self.farmer.profile.save(update_fields=['status'])
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        response = self.client.get('/api/admin/users/')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 401)

    def test_manager_can_change_farmer_to_worker(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.farmer.id}/role/',
            {'role': 'worker'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['id'], self.farmer.id)
        self.assertEqual(response.data['data']['username'], 'farmer01')
        self.assertEqual(response.data['data']['role'], UserProfile.ROLE_WORKER)
        self.assertEqual(response.data['data']['phone'], '13800000000')
        self.assertEqual(response.data['data']['status'], UserProfile.STATUS_ACTIVE)
        self.assertTrue(response.data['data']['is_active'])
        self.assertIn('created_at', response.data['data'])
        self.assertIn('updated_at', response.data['data'])

        self.farmer.profile.refresh_from_db()
        self.assertEqual(self.farmer.profile.role, UserProfile.ROLE_WORKER)
        worker = Worker.objects.get(user=self.farmer)
        self.assertEqual(worker.name, self.farmer.profile.name)
        self.assertEqual(worker.skill_tags, [])
        self.assertEqual(worker.area, '')
        self.assertEqual(worker.status, 'offline')

    def test_manager_can_change_worker_to_farmer(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.worker.id}/role/',
            {'role': 'farmer'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['role'], UserProfile.ROLE_FARMER)
        self.worker.profile.refresh_from_db()
        self.assertEqual(self.worker.profile.role, UserProfile.ROLE_FARMER)
        self.assertFalse(Worker.objects.filter(user=self.worker).exists())

    def test_manager_update_worker_name_syncs_worker_archive(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.worker.id}/',
            {
                'username': 'worker01',
                'name': '新工人名称',
                'role': 'worker',
                'phone': '13800000001',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.worker.refresh_from_db()
        self.worker.profile.refresh_from_db()
        self.worker_archive.refresh_from_db()
        self.assertEqual(self.worker.profile.name, '新工人名称')
        self.assertEqual(self.worker_archive.name, '新工人名称')

    def test_manager_can_change_user_to_manager(self):
        self.auth_as_manager()

        response = self.client.patch(
            f'/api/admin/users/{self.worker.id}/role/',
            {'role': 'manager'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], 'OK')
        self.assertEqual(response.data['data']['role'], UserProfile.ROLE_MANAGER)
        self.worker.profile.refresh_from_db()
        self.assertEqual(self.worker.profile.role, UserProfile.ROLE_MANAGER)
        self.assertFalse(Worker.objects.filter(user=self.worker).exists())

    def test_role_change_is_visible_in_admin_list_and_me(self):
        self.auth_as_manager()
        self.client.patch(
            f'/api/admin/users/{self.farmer.id}/role/',
            {'role': 'worker'},
            format='json',
        )

        list_response = self.client.get('/api/admin/users/')
        listed_user = next(
            user for user in list_response.data['data'] if user['id'] == self.farmer.id
        )
        self.assertEqual(listed_user['role'], UserProfile.ROLE_WORKER)

        token = self.login_token(username='farmer01', password='123456')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        me_response = self.client.get('/api/v1/auth/me')

        self.assertEqual(me_response.status_code, status.HTTP_200_OK)
        self.assertEqual(me_response.data['data']['role'], UserProfile.ROLE_WORKER)

    def test_me_returns_extended_profile_fields(self):
        self.auth_as('worker01')

        response = self.client.get('/api/v1/auth/me')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['username'], 'worker01')
        self.assertEqual(response.data['data']['phone'], '13800000001')
        self.assertEqual(response.data['data']['status'], UserProfile.STATUS_ACTIVE)

    def test_worker_can_update_own_profile_and_sync_worker_archive(self):
        self.auth_as('worker01')

        response = self.client.patch(
            '/api/v1/auth/me',
            {'name': '工人自己改名', 'phone': '13500000000'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['name'], '工人自己改名')
        self.assertEqual(response.data['data']['phone'], '13500000000')
        self.worker.profile.refresh_from_db()
        self.worker_archive.refresh_from_db()
        self.assertEqual(self.worker.profile.name, '工人自己改名')
        self.assertEqual(self.worker.profile.phone, '13500000000')
        self.assertEqual(self.worker_archive.name, '工人自己改名')

    def test_worker_can_change_own_password_with_current_password(self):
        self.auth_as('worker01')

        response = self.client.patch(
            '/api/v1/auth/me/password',
            {'current_password': '123456', 'new_password': '654321'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.worker.refresh_from_db()
        self.assertTrue(self.worker.check_password('654321'))

        self.client.credentials()
        login_response = self.client.post(
            '/api/auth/login/',
            {'username': 'worker01', 'password': '654321'},
            format='json',
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)

    def test_self_password_change_requires_correct_current_password(self):
        self.auth_as('worker01')

        response = self.client.patch(
            '/api/v1/auth/me/password',
            {'current_password': 'wrong', 'new_password': '654321'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data['code'], 'INVALID_PASSWORD')
        self.assertIn('当前密码错误', response.data['message'])

    def test_role_change_rejects_invalid_roles(self):
        self.auth_as_manager()

        for role in ['admin', 'boss', '']:
            response = self.client.patch(
                f'/api/admin/users/{self.farmer.id}/role/',
                {'role': role},
                format='json',
            )

            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(
                response.data,
                {
                    'code': 'INVALID_ROLE',
                    'message': '角色不合法',
                    'data': None,
                },
            )

    def test_farmer_gets_403_on_role_change_api(self):
        token = self.login_token(username='farmer01', password='123456')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        response = self.client.patch(
            f'/api/admin/users/{self.worker.id}/role/',
            {'role': 'farmer'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 403)

    def test_worker_gets_403_on_role_change_api(self):
        token = self.login_token(username='worker01', password='123456')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        response = self.client.patch(
            f'/api/admin/users/{self.farmer.id}/role/',
            {'role': 'worker'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['code'], 403)

    def test_anonymous_user_gets_401_on_role_change_api(self):
        response = self.client.patch(
            f'/api/admin/users/{self.farmer.id}/role/',
            {'role': 'worker'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data['code'], 401)

    def test_role_change_returns_404_for_missing_user(self):
        self.auth_as_manager()

        response = self.client.patch(
            '/api/admin/users/99999/role/',
            {'role': 'worker'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data['code'], 404)
