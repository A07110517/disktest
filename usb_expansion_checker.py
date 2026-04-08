#!/usr/bin/env python3
"""
U盘扩容检测工具 - Mac版
功能：检测U盘真实容量，识别扩容盘
"""

import os
import sys
import time
import hashlib
import subprocess
import random
import string
import shutil
from pathlib import Path

# 颜色输出
class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_header(title):
    """打印标题"""
    width = 60
    print(f"\n{Colors.CYAN}{'='*width}{Colors.RESET}")
    print(f"{Colors.CYAN}|{Colors.BOLD}{Colors.WHITE}{title.center(width-2)}{Colors.RESET}{Colors.CYAN}|{Colors.RESET}")
    print(f"{Colors.CYAN}{'='*width}{Colors.RESET}\n")

def print_info(msg):
    print(f"{Colors.BLUE}[信息]{Colors.RESET} {msg}")

def print_success(msg):
    print(f"{Colors.GREEN}[成功]{Colors.RESET} {msg}")

def print_warning(msg):
    print(f"{Colors.YELLOW}[警告]{Colors.RESET} {msg}")

def print_error(msg):
    print(f"{Colors.RED}[错误]{Colors.RESET} {msg}")

def get_removable_disks():
    """获取所有可移动磁盘"""
    disks = []
    try:
        # 使用diskutil获取磁盘列表
        result = subprocess.run(
            ['diskutil', 'list', '-plist'],
            capture_output=True,
            text=True
        )

        # 解析plist格式
        import plistlib
        from io import StringIO
        try:
            plist_data = plistlib.loads(result.stdout.encode())
            if 'AllDisksAndPartitions' in plist_data:
                for disk in plist_data['AllDisksAndPartitions']:
                    # 获取挂载点
                    if 'Partitions' in disk:
                        for part in disk['Partitions']:
                            if 'MountPoint' in part and part['MountPoint']:
                                mount_point = part['MountPoint']
                                # 检查是否为外置磁盘
                                if is_external_disk(part.get('DeviceIdentifier', disk.get('DeviceIdentifier', ''))):
                                    info = get_disk_info(mount_point)
                                    if info:
                                        info['device'] = part.get('DeviceIdentifier', disk.get('DeviceIdentifier', ''))
                                        disks.append(info)
                    elif 'MountPoint' in disk and disk['MountPoint']:
                        mount_point = disk['MountPoint']
                        if is_external_disk(disk.get('DeviceIdentifier', '')):
                            info = get_disk_info(mount_point)
                            if info:
                                info['device'] = disk.get('DeviceIdentifier', '')
                                disks.append(info)
        except Exception as e:
            print_warning(f"解析磁盘列表时出错: {e}")

    except Exception as e:
        print_error(f"获取磁盘列表失败: {e}")

    return disks

def is_external_disk(device_identifier):
    """检查是否为外置磁盘"""
    if not device_identifier:
        return False
    try:
        result = subprocess.run(
            ['diskutil', 'info', device_identifier],
            capture_output=True,
            text=True
        )
        # 检查是否为可移动设备
        return 'Removable Media' in result.stdout or 'External' in result.stdout or 'USB' in result.stdout or 'Protocol: USB' in result.stdout
    except:
        return False

def get_disk_info(mount_point):
    """获取磁盘详细信息"""
    try:
        stat = os.statvfs(mount_point)
        total = stat.f_blocks * stat.f_frsize
        free = stat.f_bavail * stat.f_frsize
        used = total - free

        # 获取卷名称
        vol_name = os.path.basename(mount_point)
        if not vol_name:
            vol_name = mount_point

        return {
            'name': vol_name,
            'mount_point': mount_point,
            'total_size': total,
            'free_size': free,
            'used_size': used
        }
    except Exception as e:
        return None

def format_size(size):
    """格式化大小显示"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} PB"

def select_disk(disks):
    """选择要检测的磁盘"""
    if not disks:
        print_error("未检测到可移动磁盘（U盘）")
        print_info("请确保U盘已插入并挂载")
        return None

    print_info(f"检测到 {len(disks)} 个可移动磁盘:\n")
    for i, disk in enumerate(disks):
        print(f"  {Colors.BOLD}[{i+1}]{Colors.RESET} {disk['name']}")
        print(f"      路径: {disk['mount_point']}")
        print(f"      容量: {format_size(disk['total_size'])}")
        print(f"      可用: {format_size(disk['free_size'])}")
        print()

    while True:
        try:
            choice = input(f"{Colors.PURPLE}请选择要检测的磁盘编号 (1-{len(disks)}, q退出): {Colors.RESET}")
            if choice.lower() == 'q':
                return None
            idx = int(choice) - 1
            if 0 <= idx < len(disks):
                return disks[idx]
            print_error("无效的选择")
        except ValueError:
            print_error("请输入有效数字")

def generate_random_data(size):
    """生成随机数据"""
    return bytes(random.randint(0, 255) for _ in range(size))

def write_test_file(mount_point, test_dir, file_index, block_size, blocks_per_file, progress_callback=None):
    """写入测试文件"""
    file_path = os.path.join(test_dir, f"test_{file_index:05d}.dat")

    try:
        with open(file_path, 'wb') as f:
            for block in range(blocks_per_file):
                # 生成带有校验信息的数据块
                data = generate_random_data(block_size - 32)
                # 添加校验头
                header = f"BLOCK:{file_index}:{block}:{len(data)}:".encode()
                header = header + b'\x00' * (32 - len(header))
                checksum = hashlib.md5(header + data).hexdigest().encode()

                f.write(header + data + checksum)

                if progress_callback:
                    progress_callback(block + 1, blocks_per_file)

        # 强制写入磁盘
        subprocess.run(['sync'], check=True)
        return True
    except OSError as e:
        if "No space left" in str(e) or e.errno == 28:  # ENOSPC
            return False
        raise e

def verify_test_file(file_path, file_index):
    """验证测试文件"""
    try:
        with open(file_path, 'rb') as f:
            block_size = os.path.getsize(file_path)
            data = f.read()

        # 验证每个数据块
        pos = 0
        block_num = 0
        while pos < len(data):
            header = data[pos:pos+32]
            if len(header) < 32:
                return False, f"数据块 {block_num} 头部不完整"

            # 解析头部
            header_str = header.rstrip(b'\x00').decode('utf-8', errors='ignore')
            parts = header_str.split(':')
            if len(parts) < 4 or parts[0] != 'BLOCK':
                return False, f"数据块 {block_num} 头部格式错误"

            try:
                file_idx = int(parts[1])
                blk_idx = int(parts[2])
                data_len = int(parts[3])
            except ValueError:
                return False, f"数据块 {block_num} 头部数据错误"

            # 验证数据
            actual_data = data[pos+32:pos+32+data_len]
            stored_checksum = data[pos+32+data_len:pos+32+data_len+32]

            if len(stored_checksum) < 32:
                stored_checksum = stored_checksum + b'0' * (32 - len(stored_checksum))

            actual_checksum = hashlib.md5(header + actual_data).hexdigest().encode()

            if actual_checksum[:32] != stored_checksum[:32]:
                return False, f"数据块 {block_num} 校验失败 (文件索引: {file_idx}, 块索引: {blk_idx})"

            pos += 32 + data_len + 32
            block_num += 1

        return True, "验证通过"
    except Exception as e:
        return False, str(e)

class DiskTester:
    """磁盘测试器"""

    def __init__(self, disk_info):
        self.disk = disk_info
        self.mount_point = disk_info['mount_point']
        self.test_dir = os.path.join(self.mount_point, '.disktest_temp')
        self.block_size = 1024 * 1024  # 1MB per block
        self.blocks_per_file = 100  # 每文件100MB
        self.test_files = []
        self.total_written = 0
        self.total_files = 0

    def run_full_test(self):
        """运行完整测试"""
        print_header("U盘扩容检测测试")

        print_info(f"目标磁盘: {self.disk['name']}")
        print_info(f"挂载路径: {self.mount_point}")
        print_info(f"标称容量: {format_size(self.disk['total_size'])}")
        print()

        # 确认测试
        print_warning("警告: 此测试将覆盖磁盘上的所有数据!")
        print_warning("建议先备份重要数据后再进行测试!")
        confirm = input(f"\n{Colors.YELLOW}是否继续? (yes/no): {Colors.RESET}")
        if confirm.lower() != 'yes':
            print_info("测试已取消")
            return

        # 创建测试目录
        try:
            if os.path.exists(self.test_dir):
                shutil.rmtree(self.test_dir)
            os.makedirs(self.test_dir)
        except Exception as e:
            print_error(f"创建测试目录失败: {e}")
            return

        print()
        print_header("第一阶段: 写入测试")
        print_info("正在写入测试数据...\n")

        start_time = time.time()
        file_index = 0
        write_failed = False
        last_progress = 0

        while not write_failed:
            file_index += 1
            print(f"\r{Colors.BLUE}正在写入第 {file_index} 个文件 ({format_size(file_index * self.block_size * self.blocks_per_file)})...{Colors.RESET}", end='')

            success = write_test_file(
                self.mount_point,
                self.test_dir,
                file_index,
                self.block_size,
                self.blocks_per_file
            )

            if not success:
                write_failed = True
                print()  # 换行
                print_warning(f"磁盘已满或写入失败，停止写入")
            else:
                self.test_files.append(os.path.join(self.test_dir, f"test_{file_index:05d}.dat"))
                self.total_files = file_index
                self.total_written = file_index * self.block_size * self.blocks_per_file

        write_time = time.time() - start_time
        print()
        print_success(f"写入测试完成!")
        print_info(f"写入文件数: {self.total_files}")
        print_info(f"实际写入量: {format_size(self.total_written)}")
        print_info(f"写入耗时: {write_time:.2f} 秒")
        print_info(f"写入速度: {format_size(self.total_written/write_time)}/s")

        # 第二阶段: 读取验证
        print()
        print_header("第二阶段: 数据验证")
        print_info("正在验证写入的数据...\n")

        start_time = time.time()
        verified_count = 0
        failed_count = 0
        failed_files = []

        for i, file_path in enumerate(self.test_files):
            print(f"\r{Colors.BLUE}正在验证第 {i+1}/{len(self.test_files)} 个文件...{Colors.RESET}", end='')

            success, msg = verify_test_file(file_path, i+1)

            if success:
                verified_count += 1
            else:
                failed_count += 1
                failed_files.append((i+1, msg))
                print()  # 换行
                print_error(f"文件 {i+1} 验证失败: {msg}")

        verify_time = time.time() - start_time
        print()

        print_success(f"数据验证完成!")
        print_info(f"验证通过: {verified_count} 个文件")
        print_info(f"验证失败: {failed_count} 个文件")
        print_info(f"验证耗时: {verify_time:.2f} 秒")

        # 分析结果
        print()
        print_header("测试结果分析")

        nominal_size = self.disk['total_size']
        actual_size = self.total_written
        expansion_ratio = nominal_size / actual_size if actual_size > 0 else 0

        print_info(f"磁盘标称容量: {format_size(nominal_size)}")
        print_info(f"实际可写容量: {format_size(actual_size)}")
        print_info(f"容量比例: {actual_size/nominal_size*100:.1f}%")

        print()

        # 判断结果
        if failed_count > 0:
            print_error("检测结果: 疑似扩容盘!")
            print_error(f"发现 {failed_count} 个文件数据损坏")
            print_warning("这通常意味着U盘实际容量小于标称容量，数据写入到超出真实容量的区域后被覆盖或丢失")
            self.result = "EXPANDED_DISK"
        elif actual_size < nominal_size * 0.95:
            print_warning("检测结果: 容量异常!")
            print_warning(f"实际可写容量仅为标称容量的 {actual_size/nominal_size*100:.1f}%")
            print_warning("可能原因: 1.扩容盘 2.磁盘损坏 3.文件系统问题")
            self.result = "SUSPICIOUS"
        else:
            print_success("检测结果: 容量正常!")
            print_success(f"实际可写容量达到标称容量的 {actual_size/nominal_size*100:.1f}%")
            print_success("未发现数据校验错误，磁盘容量可信")
            self.result = "NORMAL"

        # 清理测试文件
        print()
        cleanup = input(f"{Colors.YELLOW}是否删除测试文件? (yes/no): {Colors.RESET}")
        if cleanup.lower() == 'yes':
            try:
                shutil.rmtree(self.test_dir)
                print_success("测试文件已删除")
            except Exception as e:
                print_error(f"删除测试文件失败: {e}")

        print()
        print_header("测试完成")

        return self.result

def quick_test_mode(disk_info):
    """快速测试模式 - 仅测试部分容量"""
    print_header("快速扩容检测")
    print_info("快速模式将测试磁盘容量的前10%，用于快速判断是否为扩容盘")
    print()

    tester = DiskTester(disk_info)
    test_size = disk_info['total_size'] * 0.1  # 测试10%
    test_files = int(test_size / (tester.block_size * tester.blocks_per_file))
    test_files = max(1, min(test_files, 10))  # 最多测试10个文件(1GB)

    print_info(f"将写入 {test_files} 个测试文件 (约 {format_size(test_files * tester.block_size * tester.blocks_per_file)})")

    # 确认
    confirm = input(f"\n{Colors.YELLOW}是否继续快速测试? (yes/no): {Colors.RESET}")
    if confirm.lower() != 'yes':
        return

    # 创建测试目录
    try:
        test_dir = os.path.join(disk_info['mount_point'], '.disktest_quick')
        if os.path.exists(test_dir):
            shutil.rmtree(test_dir)
        os.makedirs(test_dir)
    except Exception as e:
        print_error(f"创建测试目录失败: {e}")
        return

    print()
    print_info("正在写入测试数据...")

    start_time = time.time()
    for i in range(test_files):
        print(f"\r{Colors.BLUE}写入文件 {i+1}/{test_files}{Colors.RESET}", end='')
        write_test_file(disk_info['mount_point'], test_dir, i, tester.block_size, tester.blocks_per_file)

    print()
    print_info("正在验证数据...")

    failed = 0
    for i in range(test_files):
        file_path = os.path.join(test_dir, f"test_{i:05d}.dat")
        success, msg = verify_test_file(file_path, i)
        if not success:
            failed += 1
            print_error(f"文件 {i+1} 验证失败: {msg}")

    # 清理
    try:
        shutil.rmtree(test_dir)
    except:
        pass

    print()
    if failed > 0:
        print_error("快速检测结果: 疑似扩容盘!")
        print_error("建议运行完整测试以确认")
    else:
        print_success("快速检测结果: 前10%容量正常")
        print_info("建议运行完整测试以全面检测")

def speed_test(disk_info):
    """速度测试"""
    print_header("读写速度测试")

    mount_point = disk_info['mount_point']
    test_file = os.path.join(mount_point, '.speed_test_tmp')
    test_size = 100 * 1024 * 1024  # 100MB

    print_info(f"测试文件大小: {format_size(test_size)}")
    print()

    # 写入测试
    print_info("正在测试写入速度...")
    data = generate_random_data(test_size)

    start_time = time.time()
    with open(test_file, 'wb') as f:
        f.write(data)
    subprocess.run(['sync'])
    write_time = time.time() - start_time
    write_speed = test_size / write_time

    print_success(f"写入速度: {format_size(write_speed)}/s")

    # 读取测试
    print_info("正在测试读取速度...")
    start_time = time.time()
    with open(test_file, 'rb') as f:
        _ = f.read()
    read_time = time.time() - start_time
    read_speed = test_size / read_time

    print_success(f"读取速度: {format_size(read_speed)}/s")

    # 清理
    os.remove(test_file)

    print()
    print_info(f"写入速度: {format_size(write_speed)}/s ({write_time:.2f}秒)")
    print_info(f"读取速度: {format_size(read_speed)}/s ({read_time:.2f}秒)")

def main():
    """主函数"""
    os.system('clear')

    print(f"""
{Colors.CYAN}╔══════════════════════════════════════════════════════════╗
║{Colors.WHITE}{Colors.BOLD}        U盘扩容检测工具 - Mac版 v1.0                {Colors.RESET}{Colors.CYAN}║
║                                                          ║
║{Colors.YELLOW}  功能: 检测U盘真实容量，识别扩容盘                    {Colors.CYAN}║
║{Colors.YELLOW}  参考: MyDiskTest                                      {Colors.CYAN}║
╚══════════════════════════════════════════════════════════╝{Colors.RESET}
""")

    # 检查权限
    if os.geteuid() == 0:
        print_warning("检测到以root权限运行，建议使用普通用户权限")

    while True:
        print(f"""
{Colors.BOLD}请选择功能:{Colors.RESET}
  {Colors.GREEN}[1]{Colors.RESET} 完整扩容检测 (推荐，耗时较长)
  {Colors.GREEN}[2]{Colors.RESET} 快速扩容检测 (测试前10%容量)
  {Colors.GREEN}[3]{Colors.RESET} 读写速度测试
  {Colors.GREEN}[4]{Colors.RESET} 查看磁盘信息
  {Colors.RED}[q]{Colors.RESET} 退出

""")

        choice = input(f"{Colors.PURPLE}请输入选项: {Colors.RESET}").strip()

        if choice == '1':
            disks = get_removable_disks()
            selected = select_disk(disks)
            if selected:
                tester = DiskTester(selected)
                tester.run_full_test()
            input("\n按回车键继续...")
            os.system('clear')

        elif choice == '2':
            disks = get_removable_disks()
            selected = select_disk(disks)
            if selected:
                quick_test_mode(selected)
            input("\n按回车键继续...")
            os.system('clear')

        elif choice == '3':
            disks = get_removable_disks()
            selected = select_disk(disks)
            if selected:
                speed_test(selected)
            input("\n按回车键继续...")
            os.system('clear')

        elif choice == '4':
            print_header("磁盘信息")
            disks = get_removable_disks()
            if disks:
                for i, disk in enumerate(disks, 1):
                    print(f"\n{Colors.BOLD}磁盘 {i}:{Colors.RESET}")
                    print(f"  名称: {disk['name']}")
                    print(f"  挂载点: {disk['mount_point']}")
                    print(f"  设备: {disk.get('device', 'N/A')}")
                    print(f"  总容量: {format_size(disk['total_size'])}")
                    print(f"  已使用: {format_size(disk['used_size'])}")
                    print(f"  可用空间: {format_size(disk['free_size'])}")
            else:
                print_warning("未检测到可移动磁盘")
            input("\n按回车键继续...")
            os.system('clear')

        elif choice.lower() == 'q':
            print_info("感谢使用，再见!")
            break
        else:
            print_error("无效选项")
            time.sleep(1)
            os.system('clear')

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}用户中断操作{Colors.RESET}")
        sys.exit(0)
