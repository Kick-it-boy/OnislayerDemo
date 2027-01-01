// OniHunter hero character: Enhanced Input movement, a skinned hero body,
// three motion clips and a third-person camera.
#pragma once

#include "GameRepositoryCharacter.h"
#include "OniHeroCharacter.generated.h"

class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UAnimSequence;
class UAnimMontage;
class UAnimInstance;
class UInputComponent;
class UCameraComponent;
class UInputMappingContext;
class UInputAction;

UCLASS()
class GAMEREPOSITORY_API AOniHeroCharacter : public AGameRepositoryCharacter
{
	GENERATED_BODY()

public:
	AOniHeroCharacter();

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void DoMove(float Right, float Forward) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	void PlayLightCombo();
	bool IsLightAttackActive() const;
	void StartNextLightAttack();
	void ResetLightCombo();
	void PlayHeavyCombo();
	void PlayDashAttack();
	void PlayCombatMontage(UAnimMontage* Montage);
	void SetCombatSwordDrawn(bool bDrawn);

	// Skinned body driven by the existing CharacterMovement capsule.
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components", meta = (AllowPrivateAccess = "true"))
	USkeletalMeshComponent* BodyMesh;

	UPROPERTY(EditAnywhere, Category = "Hero")
	TObjectPtr<USkeletalMesh> HeroBody;

	UPROPERTY(EditAnywhere, Category = "Hero|Animation")
	TObjectPtr<UAnimSequence> IdleAnimation;

	UPROPERTY(EditAnywhere, Category = "Hero|Animation")
	TObjectPtr<UAnimSequence> RunAnimation;

	UPROPERTY(EditAnywhere, Category = "Hero|Animation")
	TObjectPtr<UAnimSequence> JumpAnimation;

	UPROPERTY(EditAnywhere, Category = "Hero|Animation")
	TSubclassOf<UAnimInstance> TerrainAnimClass;

	bool bUsingTerrainAnim = false;

	// Minimal community-animation combat preview. No hit or damage system yet.
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components", meta = (AllowPrivateAccess = "true"))
	UStaticMeshComponent* DrawnSword;

	UPROPERTY(EditAnywhere, Category = "Hero|Combat Preview")
	TObjectPtr<UStaticMesh> DrawnKatanaMesh;

	UPROPERTY(EditAnywhere, Category = "Hero|Combat Preview")
	TArray<TObjectPtr<UAnimMontage>> LightAttackMontages;

	UPROPERTY()
	TObjectPtr<UAnimMontage> ActiveLightAttackMontage;

	int32 NextLightAttackIndex = 0;
	float LightAttackEndTimeSeconds = 0.0f;
	bool bLightAttackQueued = false;

	UPROPERTY(EditAnywhere, Category = "Hero|Combat Preview")
	TObjectPtr<UAnimMontage> HeavyComboMontage;

	UPROPERTY(EditAnywhere, Category = "Hero|Combat Preview")
	TObjectPtr<UAnimMontage> DashAttackMontage;

	// Read-only pose isolation, enabled only by -HeroAuditRawAttack.
	UPROPERTY()
	TObjectPtr<UAnimSequence> AuditAttackAnimation;

	bool bCombatSwordDrawn = false;

	UPROPERTY(EditAnywhere, Category = "Hero")
	TObjectPtr<UInputMappingContext> DefaultIMC;

	enum class EHeroMotionState : uint8 { Idle, Run, Jump };
	EHeroMotionState MotionState = EHeroMotionState::Idle;

	// Optional log-only position and animation telemetry (-DojoTelemetry).
	float DojoTelemetryTime = 0.0f;
	bool DojoBoundaryReported = false;
};