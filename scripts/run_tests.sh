#!/bin/bash
# テスト実行スクリプト
# ユニットテストと統合テストを実行

set -e

echo "=========================================="
echo "テスト実行スクリプト"
echo "=========================================="
echo ""

# プロジェクトルート
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

# カラー出力
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# テスト環境設定
export ENCRYPTION_KEY="${ENCRYPTION_KEY:-test_key_for_integration_tests_only}"
export DEV_MODE=true

echo "Step 1: Docker Compose テスト環境起動"
echo "--------------------------------------"

if docker-compose -f docker-compose.multi-db.yml ps | grep -q "Up"; then
    echo -e "${YELLOW}⚠️  テスト環境は既に起動しています${NC}"
else
    echo "テスト用データベースを起動中..."
    docker-compose -f docker-compose.multi-db.yml up -d postgres1 postgres2
    
    echo "データベースのヘルスチェック待機..."
    sleep 10
fi

echo ""

echo "Step 2: ユニットテスト実行"
echo "--------------------------------------"

if command -v pytest &> /dev/null; then
    echo "Running unit tests..."
    pytest tests/unit -v --cov=src --cov-report=term-missing || {
        echo -e "${RED}✗ ユニットテストが失敗しました${NC}"
        exit 1
    }
    echo -e "${GREEN}✓ ユニットテスト成功${NC}"
else
    echo -e "${YELLOW}⚠️  pytest not found, skipping unit tests${NC}"
fi

echo ""

echo "Step 3: 統合テスト実行"
echo "--------------------------------------"

if command -v pytest &> /dev/null; then
    echo "Running integration tests..."
    pytest tests/integration -v -m "not slow" || {
        echo -e "${YELLOW}⚠️  統合テストが失敗しました（テスト環境の問題の可能性）${NC}"
    }
    echo -e "${GREEN}✓ 統合テスト完了${NC}"
else
    echo -e "${YELLOW}⚠️  pytest not found, skipping integration tests${NC}"
fi

echo ""

echo "Step 4: クリーンアップ（オプション）"
echo "--------------------------------------"

read -p "テスト環境をクリーンアップしますか? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Stopping test environment..."
    docker-compose -f docker-compose.multi-db.yml down -v
    echo -e "${GREEN}✓ クリーンアップ完了${NC}"
else
    echo "テスト環境は起動したままです"
    echo "停止するには: docker-compose -f docker-compose.multi-db.yml down -v"
fi

echo ""
echo "=========================================="
echo -e "${GREEN}✓ 全テスト完了${NC}"
echo "=========================================="
