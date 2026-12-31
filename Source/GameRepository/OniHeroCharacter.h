// OniHunter hero character: Enhanced Input movement, a skinned hero body,
// three motion clips and a third-person camera.
#pragma once

#include "GameRepositoryCharacter.h"
#include "OniHeroCharacter.generated.h"

class USkeletalMesh;
class USkeletalMeshComponent;
class UAnimSequence;
class UAnimInstance;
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

	UPROPERTY(EditAnywhere, Category = "Hero")
	TObjectPtr<UInputMappingContext> DefaultIMC;

	enum class EHeroMotionState : uint8 { Idle, Run, Jump };
	EHeroMotionState MotionState = EHeroMotionState::Idle;

	// Optional log-only position and animation telemetry (-DojoTelemetry).
	float DojoTelemetryTime = 0.0f;
	bool DojoBoundaryReported = false;
};