(animgraph `AnimGraph`
  ; Base locomotion clips run continuously for the whole body.
  (bind Idle (`SequencePlayer` :`Sequence` "/Game/hero/KatanaClear_v23/Animations/A_Hero_Idle_Breath.A_Hero_Idle_Breath" :`bLoopAnimation` true :!pos [-3520 0]))
  (bind Run (`SequencePlayer` :`Sequence` "/Game/hero/KatanaClear_v23/Animations/A_Hero_Run.A_Hero_Run" :`bLoopAnimation` true :!pos [-3520 130]))
  (bind Jump (`SequencePlayer` :`Sequence` "/Game/hero/KatanaClear_v23/Animations/A_Hero_Jump.A_Hero_Jump" :`bLoopAnimation` false :!pos [-3520 260]))
  (bind Locomotion (`BlendListByInt` :`BlendPose_0` Idle :`BlendPose_1` Run :`BlendPose_2` Jump :`ActiveChildIndex` (`self.MotionState`) :`BlendTime` [0.18 0.18 0.12] :!pos [-3200 0]))

  ; Evaluate locomotion once and share it by base and slot-underneath poses.
  (bind LocomotionCache (`SaveCachedPose` :`Pose` Locomotion :`CacheName` "LocomotionPose" :!pos [-3040 0]))
  (bind LocoForBase (`UseCachedPose` :`Cache` "LocomotionPose" :!pos [-2800 0]))
  (bind LocoForSlot (`UseCachedPose` :`Cache` "LocomotionPose" :!pos [-2800 240]))

  ; Combat montages live on UpperBodySlot so locomotion keeps running underneath.
  (bind UpperBodySlot (`Slot` :`Source` LocoForSlot :`SlotName` "UpperBodySlot" :`bAlwaysUpdateSourcePose` true :!pos [-2560 240]))

  ; Parallel blend: pelvis, legs, coat and scabbard stay on locomotion.
  ; spine_01 blends at 0.5 and spine_02 plus all descendants blend at 1.0.
  (bind UpperBodyLayer (`LayeredBoneBlend` :`BasePose` LocoForBase :`BlendPoses_0` UpperBodySlot :`BlendMode` BranchFilter :`LayerSetup` [(struct :`BranchFilters` [(struct :`BoneName` spine_01 :`BlendDepth` 2)])] :`BlendWeights` [1.0] :`bMeshSpaceRotationBlend` false :!pos [-2300 80]))

  ; Terrain IK remains downstream and now operates on locomotion legs, not attack crouches.
  (bind LocalToComponentSpace_0 (`LocalToComponentSpace` :`LocalPose` UpperBodyLayer :!pos [-2000 80]))
  (bind Pelvis (`ModifyBone` :`ComponentPose` LocalToComponentSpace_0 :`Translation` (`KismetMathLibrary.MakeVector` 0.0 0.0 (`self.PelvisOffset`)) :`BoneToModify` (struct :`BoneName` pelvis) :`TranslationMode` BMM_Additive :`RotationMode` BMM_Ignore :`ScaleMode` BMM_Ignore :`TranslationSpace` BCS_ComponentSpace :!pos [-1700 80]))
  (bind LeftLeg (`TwoBoneIK` :`ComponentPose` Pelvis :`IKBone` (struct :`BoneName` foot_l) :`EffectorLocation` (`self.LeftFootEffector`) :`JointTargetLocation` (`self.LeftKneeTarget`) :`EffectorLocationSpace` BCS_ComponentSpace :`JointTargetLocationSpace` BCS_ComponentSpace :`bAllowStretching` false :`bMaintainEffectorRelRot` true :`Alpha` (`self.LeftFootAlpha`) :!pos [-1440 80]))
  (bind RightLeg (`TwoBoneIK` :`ComponentPose` LeftLeg :`IKBone` (struct :`BoneName` foot_r) :`EffectorLocation` (`self.RightFootEffector`) :`JointTargetLocation` (`self.RightKneeTarget`) :`EffectorLocationSpace` BCS_ComponentSpace :`JointTargetLocationSpace` BCS_ComponentSpace :`bAllowStretching` false :`bMaintainEffectorRelRot` true :`Alpha` (`self.RightFootAlpha`) :!pos [-1180 80]))
  (bind LeftSole (`ModifyBone` :`ComponentPose` RightLeg :`BoneToModify` (struct :`BoneName` foot_l) :`Rotation` (`self.LeftFootRotation`) :`TranslationMode` BMM_Ignore :`RotationMode` BMM_Replace :`ScaleMode` BMM_Ignore :`RotationSpace` BCS_ComponentSpace :`Alpha` (`self.LeftFootAlpha`) :!pos [-920 80]))
  (bind RightSole (`ModifyBone` :`ComponentPose` LeftSole :`BoneToModify` (struct :`BoneName` foot_r) :`Rotation` (`self.RightFootRotation`) :`TranslationMode` BMM_Ignore :`RotationMode` BMM_Replace :`ScaleMode` BMM_Ignore :`RotationSpace` BCS_ComponentSpace :`Alpha` (`self.RightFootAlpha`) :!pos [-660 80]))

  ; Near-wall hand support is disabled in C++ while a combat montage is active.
  (bind LeftHand (`TwoBoneIK` :`ComponentPose` RightSole :`IKBone` (struct :`BoneName` hand_l) :`EffectorLocation` (`self.LeftHandEffector`) :`JointTargetLocation` (`self.LeftElbowTarget`) :`EffectorLocationSpace` BCS_ComponentSpace :`JointTargetLocationSpace` BCS_ComponentSpace :`bAllowStretching` false :`bMaintainEffectorRelRot` true :`Alpha` (`self.LeftHandAlpha`) :!pos [-400 80]))
  (bind RightHand (`TwoBoneIK` :`ComponentPose` LeftHand :`IKBone` (struct :`BoneName` hand_r) :`EffectorLocation` (`self.RightHandEffector`) :`JointTargetLocation` (`self.RightElbowTarget`) :`EffectorLocationSpace` BCS_ComponentSpace :`JointTargetLocationSpace` BCS_ComponentSpace :`bAllowStretching` false :`bMaintainEffectorRelRot` true :`Alpha` (`self.RightHandAlpha`) :!pos [-140 80]))
  (bind ComponentToLocalSpace_0 (`ComponentToLocalSpace` :`ComponentPose` RightHand :!pos [100 80]))
  (bind Output (`Root` :`Result` ComponentToLocalSpace_0 :!pos [320 80])))
